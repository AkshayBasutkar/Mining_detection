import uuid
from pathlib import Path
from typing import Literal

import rasterio
from fastapi import HTTPException, UploadFile
from rasterio.enums import Resampling
from rasterio.io import DatasetReader

from .config import settings
from .storage import storage, upload_registry

REQUIRED_BANDS = {"B2", "B3", "B4", "B8", "B11", "B12"}


def _validate_size(upload: UploadFile, limit_mb: float) -> None:
    upload.file.seek(0, 2)
    size_mb = upload.file.tell() / (1024 * 1024)
    upload.file.seek(0)
    if size_mb > limit_mb:
        raise HTTPException(
            status_code=400,
            detail=f"File {upload.filename} exceeds {limit_mb} MB limit ({size_mb:.1f} MB).",
        )


def _persist_file(upload: UploadFile, job_dir: Path) -> Path:
    file_id = uuid.uuid4().hex
    suffix = Path(upload.filename).suffix or ".dat"
    destination = job_dir / "uploads" / f"{file_id}{suffix}"
    with destination.open("wb") as dst:
        upload.file.seek(0)
        dst.write(upload.file.read())
    return destination


def _validate_raster(path: Path) -> DatasetReader:
    """Validate raster file and return dataset. Raises HTTPException with detailed error on failure."""
    try:
        dataset = rasterio.open(path)
        # Try to read metadata to ensure file is not corrupted
        _ = dataset.count
        _ = dataset.width
        _ = dataset.height
        return dataset
    except rasterio.errors.RasterioIOError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid raster file format: {str(exc)}. Please ensure the file is a valid GeoTIFF or supported raster format.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to open raster file: {str(exc)}. The file may be corrupted or in an unsupported format.",
        ) from exc


def _validate_imagery_bands(dataset: DatasetReader) -> None:
    """Validate that imagery raster contains all required bands with detailed error messages."""
    band_names = dataset.descriptions or [f"band_{i+1}" for i in range(dataset.count)]
    
    # Convert to lowercase for case-insensitive comparison (matching detect_indices.py behavior)
    band_names_lower = [name.lower() if name else "" for name in band_names]
    required_lower = {band.lower() for band in REQUIRED_BANDS}
    
    # Find missing bands
    missing = required_lower.difference(set(band_names_lower))
    
    if missing:
        # Convert back to uppercase for display
        missing_display = sorted([b.upper() for b in missing])
        # Convert None values to default band names and ensure all are strings
        found_bands = sorted([
            str(name).upper() if name is not None else f"band_{i+1}".upper()
            for i, name in enumerate(band_names)
        ])
        
        raise HTTPException(
            status_code=400,
            detail=(
                f"Satellite imagery is missing required spectral bands. "
                f"Missing bands: {', '.join(missing_display)}. "
                f"Found bands: {', '.join(found_bands) if found_bands else 'None (using default names)'}. "
                f"Required bands: B2 (Blue), B3 (Green), B4 (Red), B8 (NIR), B11 (SWIR1), B12 (SWIR2). "
                f"Please ensure your GeoTIFF contains all 6 required bands with proper band descriptions."
            ),
        )
    
    # Additional validation: check if we have at least the required number of bands
    if dataset.count < len(REQUIRED_BANDS):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Insufficient number of bands in satellite imagery. "
                f"Found {dataset.count} band(s), but {len(REQUIRED_BANDS)} bands are required. "
                f"Required bands: B2, B3, B4, B8, B11, B12."
            ),
        )


def register_raster(upload: UploadFile, raster_type: Literal["imagery", "dem", "sar"]) -> str:
    """Persist and validate user provided raster uploads."""

    _validate_size(upload, settings.MAX_RASTER_SIZE_MB)

    job_dir = storage.create_job_dir()
    saved_path = _persist_file(upload, job_dir)

    try:
        dataset = _validate_raster(saved_path)
        
        # Additional validation for imagery type
        if raster_type == "imagery":
            _validate_imagery_bands(dataset)
        
        # Validate CRS is present (warn but don't fail for DEM/SAR)
        if raster_type == "imagery" and dataset.crs is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Satellite imagery is missing coordinate reference system (CRS). "
                    "The raster must have a valid CRS defined for geospatial processing. "
                    "Please ensure your GeoTIFF includes projection information."
                ),
            )

        band_names = dataset.descriptions or [f"band_{i+1}" for i in range(dataset.count)]

        metadata = {
            "file_id": uuid.uuid4().hex,
            "filename": upload.filename,
            "path": saved_path,
            "media_type": "raster",
            "raster_type": raster_type,
            "crs": dataset.crs.to_string() if dataset.crs else None,
            "bounds": dataset.bounds,
            "transform": dataset.transform,
            "band_names": band_names,
            "resolution": dataset.res,
            "job_dir": saved_path.parent.parent,
        }
        dataset.close()
        return upload_registry.add(metadata)
    except HTTPException:
        # Re-raise HTTPExceptions (they already have proper status codes and messages)
        raise
    except Exception as exc:
        # Catch any other unexpected errors
        raise HTTPException(
            status_code=400,
            detail=f"Failed to process raster file '{upload.filename}': {str(exc)}. Please verify the file is a valid raster format.",
        ) from exc


def register_vector(upload: UploadFile) -> str:
    """Persist lease boundary vector uploads (GeoJSON/Shapefile/KML)."""

    _validate_size(upload, settings.MAX_VECTOR_SIZE_MB)
    job_dir = storage.create_job_dir()
    saved_path = _persist_file(upload, job_dir)

    metadata = {
        "file_id": uuid.uuid4().hex,
        "filename": upload.filename,
        "path": saved_path,
        "media_type": "vector",
        "job_dir": saved_path.parent.parent,
    }
    return upload_registry.add(metadata)


def resample_to_reference(src_path: Path, dst_path: Path, reference: DatasetReader) -> Path:
    """Resample a raster to match a reference dataset."""

    with rasterio.open(src_path) as src:
        kwargs = src.meta.copy()
        kwargs.update(
            {
                "height": reference.height,
                "width": reference.width,
                "transform": reference.transform,
                "crs": reference.crs,
            }
        )
        with rasterio.open(dst_path, "w", **kwargs) as dst:
            for i in range(1, src.count + 1):
                rasterio.warp.reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=reference.transform,
                    dst_crs=reference.crs,
                    resampling=Resampling.bilinear,
                )
    return dst_path

