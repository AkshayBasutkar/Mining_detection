from __future__ import annotations

import os
import urllib.request
from datetime import date
from pathlib import Path
from typing import Optional

import ee
import rasterio
from rasterio.merge import merge
from rasterio.warp import calculate_default_transform, reproject, Resampling

from .config import settings


def mask_clouds(image: ee.Image) -> ee.Image:
    """Mask clouds using QA60 band.
    
    QA60 band contains cloud mask information:
    - Bit 10: Opaque clouds
    - Bit 11: Cirrus clouds
    """
    qa = image.select('QA60')
    cloud_mask = qa.bitwiseAnd(1024).eq(0).And(qa.bitwiseAnd(2048).eq(0))
    return image.updateMask(cloud_mask).divide(10000)


class GEEUtils:
    """Google Earth Engine utilities for automated satellite data acquisition."""

    def __init__(self, service_account: Optional[str] = None, credentials_path: Optional[str] = None):
        """Initialize Google Earth Engine with project ID.
        
        Supports both browser authentication (easiest) and service account authentication.
        
        Args:
            service_account: Service account email (optional, for service account auth)
            credentials_path: Path to service account JSON credentials file (optional)
        """
        # Check for service account credentials in environment
        if not service_account:
            service_account = os.getenv('EE_SERVICE_ACCOUNT')
        if not credentials_path:
            credentials_path = os.getenv('EE_CREDENTIALS_PATH')
        # Project ID - defaults to user's project if not set
        project_id = os.getenv('EE_PROJECT_ID', 'eduai-468018')
        
        # Try service account authentication first (if provided)
        if credentials_path:
            try:
                # Set the credentials file path as environment variable for earthengine-api
                # This is the standard way to use service account credentials
                import json
                # Verify the file exists and is valid JSON
                with open(credentials_path, 'r') as f:
                    creds_data = json.load(f)
                    # Extract service account email if not provided
                    if not service_account and 'client_email' in creds_data:
                        service_account = creds_data['client_email']
                
                # Use the credentials file path - earthengine-api will read it
                # Set GOOGLE_APPLICATION_CREDENTIALS environment variable
                os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = str(Path(credentials_path).absolute())
                
                # Initialize with the credentials
                if hasattr(ee, 'ServiceAccountCredentials'):
                    # Try the ServiceAccountCredentials method if available
                    if service_account:
                        credentials = ee.ServiceAccountCredentials(service_account, credentials_path)
                    else:
                        credentials = ee.ServiceAccountCredentials(None, credentials_path)
                    # Try with project ID if provided, otherwise without
                    if project_id:
                        ee.Initialize(credentials, project=project_id)
                    else:
                        ee.Initialize(credentials)
                else:
                    # Fallback: just initialize and let it use GOOGLE_APPLICATION_CREDENTIALS
                    if project_id:
                        ee.Initialize(project=project_id)
                    else:
                        ee.Initialize()
            except FileNotFoundError:
                raise RuntimeError(
                    f"Credentials file not found: {credentials_path}. "
                    "Please verify the path is correct."
                )
            except json.JSONDecodeError:
                raise RuntimeError(
                    f"Invalid JSON in credentials file: {credentials_path}. "
                    "Please verify the file is a valid service account JSON key."
                )
            except Exception as e:
                raise RuntimeError(
                    f"Failed to initialize Google Earth Engine with service account: {str(e)}. "
                    "Please verify the service account email and credentials file path are correct. "
                    "Make sure the service account is registered in Earth Engine Code Editor."
                ) from e
        else:
            # Try to initialize with existing credentials (browser authentication)
            # For free accounts, try without project ID first
            try:
                if project_id:
                    # Try with project ID first
                    try:
                        ee.Initialize(project=project_id)
                    except Exception as project_error:
                        # If project ID fails, try without it (for free accounts)
                        error_msg = str(project_error).lower()
                        if 'permission' in error_msg or 'serviceusage' in error_msg:
                            print(f"Warning: Cannot use project '{project_id}'. Trying without project ID...")
                            ee.Initialize()
                        else:
                            raise
                else:
                    # No project ID specified, initialize without it
                    ee.Initialize()
            except Exception as init_error:
                # Check if it's an authentication error
                error_msg = str(init_error).lower()
                if 'credentials' in error_msg or 'authenticate' in error_msg or 'not found' in error_msg:
                    # Provide clear instructions for browser authentication
                    raise RuntimeError(
                        "Google Earth Engine authentication required.\n\n"
                        "BROWSER AUTHENTICATION (Easiest - No gcloud needed!):\n"
                        "  Run: python authenticate_gee.py\n"
                        "  OR: python -c \"import ee; ee.Authenticate(auth_mode='localhost'); ee.Initialize()\"\n\n"
                        "This will:\n"
                        "  1. Open a browser window\n"
                        "  2. Ask you to sign in with your Google account\n"
                        "  3. Show you an authorization code\n"
                        "  4. You paste the code back into the terminal\n"
                        "  5. Credentials are saved automatically\n\n"
                        "ALTERNATIVE: Service Account (For production/automation):\n"
                        "  1. Create a service account in Google Cloud Console\n"
                        "  2. Enable Earth Engine API for the project\n"
                        "  3. Download the service account JSON key\n"
                        "  4. Set environment variable: EE_CREDENTIALS_PATH=/path/to/key.json\n"
                        "  5. Register service account in Earth Engine Code Editor\n\n"
                        "See GEE_AUTHENTICATION.md for detailed instructions.\n"
                        "See: https://developers.google.com/earth-engine/guides/python_install"
                    ) from init_error
                elif 'permission' in error_msg or 'serviceusage' in error_msg:
                    # Project permission error - suggest using without project ID
                    raise RuntimeError(
                        f"Permission error with project ID: {project_id}\n\n"
                        "SOLUTION: Use Earth Engine without a project ID (works for free accounts):\n"
                        "  Unset the project ID environment variable:\n"
                        "    $env:EE_PROJECT_ID=$null  (PowerShell)\n"
                        "    unset EE_PROJECT_ID  (Linux/Mac)\n\n"
                        "Or set it to your own Google Cloud project ID:\n"
                        "  1. Create a project in Google Cloud Console\n"
                        "  2. Enable Earth Engine API\n"
                        "  3. Set: $env:EE_PROJECT_ID=\"your-project-id\"\n\n"
                        "For free accounts, you can use Earth Engine without a project ID.\n"
                        f"Original error: {str(init_error)}"
                    ) from init_error
                else:
                    raise RuntimeError(
                        f"Failed to initialize Google Earth Engine: {str(init_error)}. "
                        f"{f'Project ID: {project_id}' if project_id else 'No project ID specified'}"
                    ) from init_error
        
        # Define satellite collections
        self.sentinel2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
        self.sentinel1 = ee.ImageCollection('COPERNICUS/S1_GRD')
        self.srtm = ee.Image('USGS/SRTMGL1_003')
        self.alos = ee.Image('JAXA/ALOS/AW3D30/V3_2')

    @staticmethod
    def _normalize_geojson(geojson: dict) -> dict:
        """Normalize GeoJSON to geometry format (extract from FeatureCollection if needed)."""
        geom_type = geojson.get("type", "").upper()
        
        if geom_type == "FEATURECOLLECTION":
            # Extract geometry from first feature
            features = geojson.get("features", [])
            if not features:
                raise ValueError("FeatureCollection has no features")
            feature = features[0]
            if isinstance(feature, dict) and "geometry" in feature:
                return feature["geometry"]
            else:
                raise ValueError("FeatureCollection feature missing geometry")
        elif geom_type == "FEATURE":
            # Extract geometry from feature
            if "geometry" in geojson:
                return geojson["geometry"]
            else:
                raise ValueError("Feature missing geometry")
        elif geom_type in ("POLYGON", "MULTIPOLYGON"):
            # Already a geometry, return as-is
            return geojson
        else:
            raise ValueError(f"Unsupported GeoJSON type: {geom_type}. Expected Polygon, MultiPolygon, Feature, or FeatureCollection.")

    @staticmethod
    def _geojson_to_ee_geometry(geojson: dict) -> ee.Geometry:
        """Convert GeoJSON to Earth Engine geometry."""
        # Normalize GeoJSON first (handle FeatureCollection/Feature)
        geometry = GEEUtils._normalize_geojson(geojson)
        geom_type = geometry.get("type", "").upper()
        
        if geom_type == "POLYGON":
            coords = geometry["coordinates"]
            return ee.Geometry.Polygon(coords)
        elif geom_type == "MULTIPOLYGON":
            coords = geometry["coordinates"]
            return ee.Geometry.MultiPolygon(coords)
        else:
            raise ValueError(f"Unsupported geometry type: {geom_type}. Expected Polygon or MultiPolygon.")

    @staticmethod
    def _download_file(url: str, output_path: Path) -> None:
        """Download file from URL to output path."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, output_path)

    def download_sentinel2_aoi(
        self,
        aoi_geojson: dict,
        start_date: date,
        end_date: date,
        output_path: Path,
        bands: Optional[list[str]] = None,
        max_cloud_cover: float = 20.0,
    ) -> Path:
        """Download Sentinel-2 imagery for given AOI and date range.
        
        Args:
            aoi_geojson: GeoJSON polygon/multipolygon defining area of interest
            start_date: Start date for image collection
            end_date: End date for image collection
            output_path: Path where GeoTIFF will be saved
            bands: List of band names to download. Defaults to required bands: B2, B3, B4, B8, B11, B12
            max_cloud_cover: Maximum cloud cover percentage (0-100)
            
        Returns:
            Path to downloaded GeoTIFF file
        """
        if bands is None:
            # Default bands: B2(Blue), B3(Green), B4(Red), B8(NIR), B11(SWIR1), B12(SWIR2)
            bands = ['B2', 'B3', 'B4', 'B8', 'B11', 'B12']
        
        # Convert GeoJSON to Earth Engine geometry
        aoi = self._geojson_to_ee_geometry(aoi_geojson)
        
        # Filter collection
        collection = (
            self.sentinel2
            .filterDate(start_date.isoformat(), end_date.isoformat())
            .filterBounds(aoi)
            .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', max_cloud_cover))
        )
        
        # Check if collection has any images
        count = collection.size().getInfo()
        if count == 0:
            raise ValueError(
                f"No Sentinel-2 images found for AOI between {start_date} and {end_date} "
                f"with cloud cover < {max_cloud_cover}%"
            )
        
        # Create cloud-free composite
        composite = collection.map(mask_clouds).median().clip(aoi)
        composite = composite.select(bands)
        
        # Get download URL for all bands at once
        try:
            url = composite.getDownloadURL({
                'region': aoi,
                'scale': 10,  # 10m resolution
                'crs': 'EPSG:4326',
                'format': 'GEO_TIFF'
            })
            
            # Download the file
            self._download_file(url, output_path)
            
            # Verify the file was downloaded correctly
            if not output_path.exists() or output_path.stat().st_size == 0:
                raise RuntimeError("Downloaded file is empty or missing")
            
            # Set band descriptions so they can be identified later
            self._set_band_descriptions(output_path, bands)
            
            return output_path
            
        except Exception as e:
            raise RuntimeError(f"Failed to download Sentinel-2 data from Google Earth Engine: {str(e)}") from e

    def download_dem(
        self,
        aoi_geojson: dict,
        output_path: Path,
        source: str = "SRTM",
    ) -> Path:
        """Download DEM data for given AOI.
        
        Args:
            aoi_geojson: GeoJSON polygon/multipolygon defining area of interest
            output_path: Path where GeoTIFF will be saved
            source: DEM source - "SRTM" (30m) or "ALOS" (30m)
            
        Returns:
            Path to downloaded GeoTIFF file
        """
        # Convert GeoJSON to Earth Engine geometry
        aoi = self._geojson_to_ee_geometry(aoi_geojson)
        
        try:
            if source.upper() == "SRTM":
                dem_image = self.srtm.clip(aoi)
            elif source.upper() == "ALOS" or source.upper() == "AW3D30":
                dem_image = self.alos.select('AVE_DSM').clip(aoi)
            else:
                raise ValueError(f"Unknown DEM source: {source}. Use 'SRTM' or 'ALOS'")
            
            # Get download URL
            url = dem_image.getDownloadURL({
                'region': aoi,
                'scale': 30,  # 30m resolution for DEM
                'crs': 'EPSG:4326',
                'format': 'GEO_TIFF'
            })
            
            # Download the file
            self._download_file(url, output_path)
            
            # Verify the file was downloaded correctly
            if not output_path.exists() or output_path.stat().st_size == 0:
                raise RuntimeError("Downloaded DEM file is empty or missing")
            
            return output_path
            
        except Exception as e:
            raise RuntimeError(f"Failed to download DEM data from Google Earth Engine: {str(e)}") from e

    @staticmethod
    def _set_band_descriptions(raster_path: Path, band_names: list[str]) -> None:
        """Set band descriptions in GeoTIFF to match required band names."""
        try:
            with rasterio.open(raster_path, "r+") as dst:
                descriptions = list(dst.descriptions) if dst.descriptions else [None] * dst.count
                
                for i, band_name in enumerate(band_names):
                    if i < dst.count:
                        descriptions[i] = band_name
                
                dst.descriptions = tuple(descriptions)
        except Exception:
            # If we can't set descriptions, that's okay - the bands should still work
            # The _read_bands method will map by index position
            pass

