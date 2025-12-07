from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Dict, Literal, Optional

import geopandas as gpd
import numpy as np
import rasterio
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from rasterio.mask import mask

from .compare_with_lease import IllegalMiningAnalyzer
from .config import settings
from .detect_indices import MiningDetector
from .gee_utils import GEEUtils
from .ingest_utils import register_raster, register_vector
from .models import DetectionRequest, JobStatus, UploadResponse
from .preprocess import Preprocessor
from .storage import storage, upload_registry

app = FastAPI(
    title="Illegal Mining Detection API",
    description="Pipeline for detecting and classifying mining activities from uploaded datasets.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

analysis_results: Dict[str, Dict] = {}
preprocessor = Preprocessor()
detector = MiningDetector()
analyzer = IllegalMiningAnalyzer()


def _copy_into_job(job_dir: Path, metadata: Dict, target_name: str) -> Path:
    uploads_dir = job_dir / "uploads"
    uploads_dir.mkdir(exist_ok=True)
    destination = uploads_dir / target_name
    shutil.copy(metadata["path"], destination)
    return destination


def _extract_polygon_elevations(
    comparison_gdf: gpd.GeoDataFrame, dem_path: Path
) -> gpd.GeoDataFrame:
    """Extract elevation values from DEM for each polygon in the GeoDataFrame.
    
    Args:
        comparison_gdf: GeoDataFrame with polygons in EPSG:4326
        dem_path: Path to DEM GeoTIFF file
        
    Returns:
        GeoDataFrame with elevation_m column added
    """
    # Ensure CRS is EPSG:4326 for coordinate matching
    gdf_4326 = comparison_gdf.to_crs("EPSG:4326") if comparison_gdf.crs != "EPSG:4326" else comparison_gdf
    
    elevations = []
    
    try:
        with rasterio.open(dem_path) as dem:
            for idx, row in gdf_4326.iterrows():
                geom = row.geometry
                elevation = 0.0
                
                try:
                    # Extract DEM values for this polygon
                    out_image, out_transform = mask(dem, [geom], crop=True, nodata=dem.nodata)
                    
                    # Calculate mean elevation, excluding nodata values
                    if out_image.size > 0:
                        valid_data = out_image[out_image != dem.nodata]
                        if valid_data.size > 0:
                            elevation = float(np.nanmean(valid_data))
                        else:
                            # If all data is nodata, try using polygon centroid
                            centroid = geom.centroid
                            # Sample at centroid
                            for val in dem.sample([(centroid.x, centroid.y)]):
                                if val[0] != dem.nodata and not np.isnan(val[0]):
                                    elevation = float(val[0])
                                    break
                except Exception:
                    # If mask fails, try sampling at centroid
                    try:
                        centroid = geom.centroid
                        for val in dem.sample([(centroid.x, centroid.y)]):
                            if val[0] != dem.nodata and not np.isnan(val[0]):
                                elevation = float(val[0])
                                break
                    except Exception:
                        elevation = 0.0
                
                elevations.append(round(elevation, 2))
    except Exception:
        # If DEM file doesn't exist or can't be opened, set all elevations to 0
        elevations = [0.0] * len(gdf_4326)
    
    # Add elevation column
    result_gdf = gdf_4326.copy()
    result_gdf["elevation_m"] = elevations
    return result_gdf


async def _run_analysis(job_id: str, payload: DetectionRequest) -> None:
    try:
        job_dir = storage.create_job_dir(job_id)
        status = analysis_results[job_id]
        
        # Validate request
        if not payload.auto_download:
            if not payload.raster_file_id or not payload.dem_file_id:
                raise ValueError(
                    "Either auto_download must be True, or both raster_file_id and dem_file_id must be provided."
                )
        
        # Get lease boundary (always required)
        lease_meta = upload_registry.get(payload.lease_file_id)
        lease_path = _copy_into_job(job_dir, lease_meta, Path(lease_meta["path"]).name)
        
        # Handle data acquisition (automated or manual)
        if payload.auto_download:
            status.update({"progress": 5, "message": "Downloading satellite data from Google Earth Engine"})
            
            try:
                gee = GEEUtils()
            except Exception as e:
                error_msg = str(e)
                if "authentication required" in error_msg.lower() or "credentials" in error_msg.lower():
                    raise RuntimeError(
                        f"{error_msg}\n\n"
                        "To authenticate with browser (easiest method), run:\n"
                        "  python -c \"import ee; ee.Authenticate(); ee.Initialize()\"\n\n"
                        "See GEE_AUTHENTICATION.md for detailed instructions."
                    ) from e
                else:
                    raise RuntimeError(
                        f"Failed to initialize Google Earth Engine: {error_msg}. "
                        "See GEE_AUTHENTICATION.md for authentication help."
                    ) from e
            
            # Download Sentinel-2 imagery
            status.update({"progress": 10, "message": "Downloading Sentinel-2 imagery from Google Earth Engine"})
            imagery_path = job_dir / "uploads" / "imagery.tif"
            imagery_path.parent.mkdir(parents=True, exist_ok=True)
            gee.download_sentinel2_aoi(
                payload.aoi.geojson,
                payload.start_date,
                payload.end_date,
                imagery_path,
                max_cloud_cover=payload.max_cloud_cover,
            )
            
            # Download DEM
            status.update({"progress": 20, "message": f"Downloading {payload.dem_source} DEM data from Google Earth Engine"})
            dem_path = job_dir / "uploads" / "dem.tif"
            gee.download_dem(
                payload.aoi.geojson,
                dem_path,
                source=payload.dem_source,
            )
        else:
            # Manual upload flow
            status.update({"progress": 10, "message": "Validating uploads"})
            
            imagery_meta = upload_registry.get(payload.raster_file_id)
            dem_meta = upload_registry.get(payload.dem_file_id)
            sar_meta = (
                upload_registry.get(payload.optional_sar_file_id)
                if payload.optional_sar_file_id
                else None
            )
            
            imagery_path = _copy_into_job(job_dir, imagery_meta, "imagery.tif")
            dem_path = _copy_into_job(job_dir, dem_meta, "dem.tif")
            if sar_meta:
                _copy_into_job(job_dir, sar_meta, "sar.tif")

        status.update({"progress": 30, "message": "Preprocessing rasters"})
        _, normalized_imagery = preprocessor.prepare_imagery(
            imagery_path, payload.aoi.geojson, job_dir
        )
        dem_filled = preprocessor.prepare_dem(dem_path, payload.aoi.geojson, job_dir)
        aligned_dem = job_dir / "dem_aligned.tif"
        preprocessor.align_rasters(normalized_imagery, dem_filled, aligned_dem)

        status.update({"progress": 50, "message": "Detecting mining candidates"})
        detection = detector.detect(normalized_imagery, job_dir)

        status.update({"progress": 70, "message": "Comparing with lease boundaries"})
        lease_gdf = analyzer.read_lease(lease_path)
        analysis = analyzer.compare(detection.polygons, lease_gdf, job_dir)

        status.update({"progress": 85, "message": "Extracting elevation data"})
        # Extract elevation data from DEM for 3D visualization
        comparison_gdf = analysis.comparison.to_crs("EPSG:4326")
        comparison_gdf = _extract_polygon_elevations(comparison_gdf, aligned_dem)

        status.update({"progress": 90, "message": "Packaging outputs"})
        detection_geojson = detection.polygons.to_crs("EPSG:4326").__geo_interface__
        # Convert comparison GeoDataFrame to GeoJSON FeatureCollection
        comparison_geojson = json.loads(comparison_gdf.to_json())

        status.update(
            {
                "progress": 100,
                "status": "completed",
                "message": "Analysis complete",
                "results": {
                    "detection_results": {"polygons": detection_geojson},
                    "comparison_results": comparison_geojson,
                    "summary_statistics": analysis.summary_stats,
                    "export_files": {k: str(v) for k, v in analysis.export_paths.items()},
                    "job_dir": str(job_dir),
                },
            }
        )
    except Exception as exc:  # noqa: BLE001
        analysis_results[job_id].update({"status": "failed", "message": str(exc), "progress": 100})


@app.post("/api/upload-raster", response_model=UploadResponse)
async def upload_raster(
    raster_type: Literal["imagery", "dem", "sar"],
    file: UploadFile = File(...),
):
    file_id = register_raster(file, raster_type)
    return UploadResponse(file_id=file_id, filename=file.filename, message="Upload successful")


@app.post("/api/upload-lease", response_model=UploadResponse)
async def upload_lease(file: UploadFile = File(...)):
    file_id = register_vector(file)
    return UploadResponse(file_id=file_id, filename=file.filename, message="Upload successful")


@app.post("/api/detect")
async def detect_illegal_mining(
    request: DetectionRequest, background_tasks: BackgroundTasks
):
    # Validate request
    if not request.auto_download:
        if not request.raster_file_id or not request.dem_file_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Either auto_download must be True, or both raster_file_id and dem_file_id must be provided. "
                    "When auto_download=True, satellite imagery and DEM will be automatically downloaded from Google Earth Engine."
                ),
            )
    
    job_id = str(uuid.uuid4())
    analysis_results[job_id] = {
        "job_id": job_id,
        "status": "processing",
        "message": "Queued for processing",
        "progress": 0,
    }
    background_tasks.add_task(_run_analysis, job_id, request)
    return {"job_id": job_id, "status": "processing"}


def _get_job(job_id: str) -> Dict:
    if job_id not in analysis_results:
        raise HTTPException(status_code=404, detail="Unknown job")
    return analysis_results[job_id]


@app.get("/api/results/{job_id}", response_model=JobStatus)
async def get_results(job_id: str):
    return _get_job(job_id)


@app.get("/api/illegal-mining-results/{job_id}", response_model=JobStatus)
async def get_illegal_mining_results(job_id: str):
    """Alternative endpoint name for /api/results/{job_id} - matches the plan specification."""
    return _get_job(job_id)


@app.get("/api/download/{job_id}/{file_type}")
async def download_export(job_id: str, file_type: Literal["geojson", "csv"]):
    job = _get_job(job_id)
    exports = job.get("results", {}).get("export_files", {})
    if file_type not in exports:
        raise HTTPException(status_code=404, detail="File not ready")
    path = Path(exports[file_type])
    storage.ensure_file_exists(path)
    media_type = "application/json" if file_type == "geojson" else "text/csv"
    return FileResponse(path, filename=path.name, media_type=media_type)


@app.get("/api/report/{job_id}")
async def download_report(job_id: str):
    """Generate and download PDF report for completed analysis."""
    job = _get_job(job_id)
    results = job.get("results", {})
    summary = results.get("summary_statistics")
    
    if not summary:
        error_response = JSONResponse(
            content={"detail": "Summary not ready"},
            status_code=404,
        )
        error_response.headers["Access-Control-Allow-Origin"] = "*"
        error_response.headers["Access-Control-Allow-Methods"] = "GET"
        error_response.headers["Access-Control-Allow-Headers"] = "*"
        return error_response
    
    # Generate PDF report
    # Get job_dir from results or construct from job_id
    job_dir_str = results.get("job_dir")
    if job_dir_str:
        job_dir = Path(job_dir_str)
    else:
        # Fallback: construct path from job_id
        job_dir = storage.root / job_id
    
    # Ensure exports directory exists
    exports_dir = job_dir / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = exports_dir / "report.pdf"
    
    try:
        from .report_generator import generate_pdf_report
        
        job_name = job.get("job_name") or None
        comparison_results = results.get("comparison_results")
        
        generate_pdf_report(
            job_id=job_id,
            summary_stats=summary,
            output_path=pdf_path,
            job_name=job_name,
            comparison_results=comparison_results,
        )
        
        storage.ensure_file_exists(pdf_path)
        
        # Read the PDF file and return with proper headers
        with open(pdf_path, "rb") as f:
            pdf_content = f.read()
        
        return Response(
            content=pdf_content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="mining-report-{job_id}.pdf"',
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET",
                "Access-Control-Allow-Headers": "*",
            },
        )
    except Exception as e:
        # Return error with CORS headers
        error_response = JSONResponse(
            content={"detail": f"Failed to generate PDF report: {str(e)}"},
            status_code=500,
        )
        error_response.headers["Access-Control-Allow-Origin"] = "*"
        error_response.headers["Access-Control-Allow-Methods"] = "GET"
        error_response.headers["Access-Control-Allow-Headers"] = "*"
        return error_response


@app.get("/api/mining-boundaries")
async def demo_leases():
    demo_geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"lease_id": "demo-1", "lease_name": "Demo Lease"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [77.0, 23.0],
                            [77.5, 23.0],
                            [77.5, 23.5],
                            [77.0, 23.5],
                            [77.0, 23.0],
                        ]
                    ],
                },
            }
        ],
    }
    return demo_geojson


@app.get("/api/satellite-data")
async def demo_satellite_data():
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"mining_id": "demo-mining-1", "status": "illegal"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [78.0, 24.0],
                            [78.3, 24.0],
                            [78.3, 24.3],
                            [78.0, 24.3],
                            [78.0, 24.0],
                        ]
                    ],
                },
            }
        ],
    }


@app.post("/api/analyze/illegal-mining-detection")
async def analyze_illegal_mining_detection(
    request: DetectionRequest, background_tasks: BackgroundTasks
):
    """Alternative endpoint name for /api/detect - matches the plan specification."""
    return await detect_illegal_mining(request, background_tasks)


@app.get("/api/health")
async def health_check():
    """Health check endpoint. Also checks Google Earth Engine availability."""
    gee_available = False
    gee_error = None
    try:
        gee = GEEUtils()
        gee_available = True
    except Exception as e:
        gee_error = str(e) if e else "Unknown error"
        # Provide helpful error message
        error_str = str(e) if e else ""
        if error_str and ("authenticate" in error_str.lower() or "initialize" in error_str.lower()):
            gee_error = "Google Earth Engine authentication required. Run 'earthengine authenticate' or set up service account credentials."
    
    return {
        "api": "illegal-mining",
        "status": "ok",
        "modules": {
            "preprocess": True,
            "detector": True,
            "analyzer": True,
            "gee": gee_available,
        },
        "gee_error": gee_error if not gee_available else None,
    }


