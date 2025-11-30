from __future__ import annotations

import json
import os
import time
import urllib.request
import urllib.error
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Optional

import rasterio
from rasterio.merge import merge

from .config import settings


class CDSEUtils:
    """Copernicus Data Space Ecosystem utilities for automated satellite data acquisition."""

    def __init__(self, email: Optional[str] = None, password: Optional[str] = None):
        """Initialize CDSE API client with OAuth2 authentication.
        
        Args:
            email: CDSE account email. If not provided, uses CDSE_EMAIL env var.
            password: CDSE account password. If not provided, uses CDSE_PASSWORD env var.
        """
        self.email = email or os.getenv("CDSE_EMAIL")
        self.password = password or os.getenv("CDSE_PASSWORD")
        
        if not self.email or not self.password:
            raise RuntimeError(
                "CDSE email and password required. "
                "Set CDSE_EMAIL and CDSE_PASSWORD environment variables or pass them as parameters. "
                "Register at: https://dataspace.copernicus.eu/"
            )
        
        self.base_url = "https://sh.dataspace.copernicus.eu"
        self.token_url = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
        self.access_token = None
        self.token_expires_at = None
        
        # Authenticate and get access token
        self._authenticate()

    def _authenticate(self) -> None:
        """Authenticate with CDSE using OAuth2 and get access token."""
        auth_data = {
            "client_id": "cdse-public",
            "username": self.email,
            "password": self.password,
            "grant_type": "password",
        }
        
        try:
            req = urllib.request.Request(
                self.token_url,
                data=urllib.parse.urlencode(auth_data).encode(),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST"
            )
            
            with urllib.request.urlopen(req) as response:
                token_response = json.loads(response.read())
            
            self.access_token = token_response.get("access_token")
            expires_in = token_response.get("expires_in", 3600)  # Default 1 hour
            
            if not self.access_token:
                raise RuntimeError("Failed to get access token from CDSE. Check your email and password.")
            
            # Store expiration time (with 5 minute buffer)
            self.token_expires_at = time.time() + expires_in - 300
            
        except urllib.error.HTTPError as e:
            error_body = e.read().decode() if e.fp else "No error details"
            if e.code == 401:
                raise RuntimeError(
                    "CDSE authentication failed. Please check your email and password. "
                    f"Error: {error_body}"
                ) from e
            raise RuntimeError(f"Failed to authenticate with CDSE: {e.code} {e.reason}. {error_body}") from e
        except Exception as e:
            raise RuntimeError(f"Failed to authenticate with CDSE: {str(e)}") from e

    def _get_headers(self) -> dict:
        """Get headers with valid access token, refreshing if needed."""
        # Refresh token if expired or about to expire
        if not self.access_token or (self.token_expires_at and time.time() >= self.token_expires_at):
            self._authenticate()
        
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _geojson_to_bbox(geojson: dict) -> tuple[float, float, float, float]:
        """Extract bounding box from GeoJSON polygon/multipolygon."""
        geom_type = geojson.get("type", "").upper()
        
        if geom_type == "POLYGON":
            coords = geojson["coordinates"][0]  # Exterior ring
        elif geom_type == "MULTIPOLYGON":
            # Get all coordinates from all polygons
            all_coords = []
            for poly in geojson["coordinates"]:
                all_coords.extend(poly[0])  # Exterior ring of each polygon
            coords = all_coords
        else:
            raise ValueError(f"Unsupported geometry type: {geom_type}. Expected Polygon or MultiPolygon.")
        
        # Calculate bounding box
        lons = [coord[0] for coord in coords]
        lats = [coord[1] for coord in coords]
        
        return (min(lons), min(lats), max(lons), max(lats))

    @staticmethod
    def _geojson_to_wkt(geojson: dict) -> str:
        """Convert GeoJSON to WKT format for CDSE API."""
        geom_type = geojson.get("type", "").upper()
        
        if geom_type == "POLYGON":
            coords = geojson["coordinates"][0]  # Exterior ring
            # Close the polygon if not already closed
            if coords[0] != coords[-1]:
                coords = coords + [coords[0]]
            wkt_coords = ", ".join([f"{lon} {lat}" for lon, lat in coords])
            return f"POLYGON(({wkt_coords}))"
        elif geom_type == "MULTIPOLYGON":
            # Convert to single polygon (use first polygon or union)
            # For simplicity, use the first polygon
            coords = geojson["coordinates"][0][0]
            if coords[0] != coords[-1]:
                coords = coords + [coords[0]]
            wkt_coords = ", ".join([f"{lon} {lat}" for lon, lat in coords])
            return f"POLYGON(({wkt_coords}))"
        else:
            raise ValueError(f"Unsupported geometry type: {geom_type}")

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
            bands: List of band names to download. Defaults to required bands: B02, B03, B04, B08, B11, B12
            max_cloud_cover: Maximum cloud cover percentage (0-100)
           
            
        Returns:
            Path to downloaded GeoTIFF file
        """
        if bands is None:
            # CDSE uses B02, B03, etc. (with zero-padded numbers)
            bands = ["B02", "B03", "B04", "B08", "B11", "B12"]
        
        # Convert GeoJSON to WKT for CDSE API
        wkt_geometry = self._geojson_to_wkt(aoi_geojson)
        bbox = self._geojson_to_bbox(aoi_geojson)
        
        # Search for available images
        search_url = f"{self.base_url}/api/v1/catalog/1.0.0/search"
        
        search_payload = {
            "collections": ["sentinel-s2-l2a"],
            "bbox": list(bbox),
            "datetime": f"{start_date.isoformat()}/{end_date.isoformat()}",
            "filter": {
                "op": "and",
                "args": [
                    {
                        "op": "<=",
                        "args": [{"property": "eo:cloud_cover"}, max_cloud_cover]
                    }
                ]
            },
            "limit": 100
        }
        
        try:
            # Search for images
            req = urllib.request.Request(
                search_url,
                data=json.dumps(search_payload).encode(),
                headers=self._get_headers(),
                method="POST"
            )
            
            with urllib.request.urlopen(req) as response:
                search_results = json.loads(response.read())
            
            if not search_results.get("features"):
                raise ValueError(
                    f"No Sentinel-2 images found for AOI between {start_date} and {end_date} "
                    f"with cloud cover < {max_cloud_cover}%"
                )
            
            # Use Processing API to get composite image
            # For simplicity, we'll use the first suitable image or create a median composite
            # CDSE Processing API endpoint
            process_url = f"{self.base_url}/api/v1/process"
            
            # Create evalscript for required bands
            evalscript = f"""
//VERSION=3
function setup() {{
    return {{
        input: [{{
            bands: {json.dumps(bands)},
            units: "DN"
        }}],
        output: {{
            id: "default",
            bands: {len(bands)},
            sampleType: "UINT16"
        }}
    }};
}}

function evaluatePixel(sample) {{
    return [{", ".join([f"sample.{band}" for band in bands])}];
}}
"""
            
            process_payload = {
                "input": {
                    "bounds": {
                        "bbox": list(bbox),
                        "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}
                    },
                    "data": [{
                        "type": "sentinel-2-l2a",
                        "dataFilter": {
                            "timeRange": {
                                "from": start_date.isoformat(),
                                "to": end_date.isoformat()
                            },
                            "maxCloudCoverage": max_cloud_cover
                        },
                        "processing": {
                            "upsampling": "BILINEAR",
                            "downsampling": "BILINEAR"
                        }
                    }]
                },
                "output": {
                    "width": 512,  # Will be adjusted based on AOI
                    "height": 512,
                    "responses": [{
                        "identifier": "default",
                        "format": {"type": "image/tiff"}
                    }]
                },
                "evalscript": evalscript
            }
            
            # Calculate appropriate width/height based on bbox
            lon_diff = bbox[2] - bbox[0]
            lat_diff = bbox[3] - bbox[1]
            # Approximate pixels (10m resolution for Sentinel-2)
            width = max(512, int(lon_diff * 111000 / 10))  # ~111km per degree
            height = max(512, int(lat_diff * 111000 / 10))
            process_payload["output"]["width"] = min(width, 2500)  # API limit
            process_payload["output"]["height"] = min(height, 2500)
            
            # Request processing
            req = urllib.request.Request(
                process_url,
                data=json.dumps(process_payload).encode(),
                headers=self._get_headers(),
                method="POST"
            )
            
            with urllib.request.urlopen(req) as response:
                # CDSE returns image data
                image_data = response.read()
            
            # Save to file
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(image_data)
            
            # Set band descriptions
            self._set_band_descriptions(output_path, bands)
            
            return output_path
            
        except urllib.error.HTTPError as e:
            error_body = e.read().decode() if e.fp else "No error details"
            raise RuntimeError(
                f"CDSE API error: {e.code} {e.reason}. {error_body}. "
                "Please check your API key and account status."
            ) from e
        except Exception as e:
            raise RuntimeError(f"Failed to download Sentinel-2 data from CDSE: {str(e)}") from e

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
            source: DEM source - "SRTM" (30m) or "AW3D30" (30m)
            
        Returns:
            Path to downloaded GeoTIFF file
        """
        bbox = self._geojson_to_bbox(aoi_geojson)
        
        try:
            if source.upper() == "SRTM":
                # Use CDSE for SRTM or fallback to AWS Open Data
                # For now, use a simple approach: download from AWS Open Data SRTM
                # This is free and doesn't require authentication
                self._download_srtm_aws(bbox, output_path)
            elif source.upper() == "AW3D30" or source.upper() == "ALOS":
                # Use CDSE Processing API for AW3D30
                self._download_aw3d30_cdse(aoi_geojson, output_path)
            else:
                raise ValueError(f"Unknown DEM source: {source}. Use 'SRTM' or 'AW3D30'")
            
            return output_path
            
        except Exception as e:
            raise RuntimeError(f"Failed to download DEM data: {str(e)}") from e

    def _download_srtm_aws(self, bbox: tuple[float, float, float, float], output_path: Path) -> None:
        """Download SRTM DEM from AWS Open Data (free, no auth required)."""
        # AWS Open Data SRTM is available at s3://elevation-tiles-prod
        # We'll use a tile-based approach
        # For simplicity, download a single tile covering the bbox
        
        # Calculate tile indices (SRTM tiles are 1x1 degree)
        min_lat = int(bbox[1])
        max_lat = int(bbox[3]) + 1
        min_lon = int(bbox[0])
        max_lon = int(bbox[2]) + 1
        
        tiles = []
        for lat in range(min_lat, max_lat):
            for lon in range(min_lon, max_lon):
                # SRTM tile naming: N/S followed by lat, E/W followed by lon
                ns = "N" if lat >= 0 else "S"
                ew = "E" if lon >= 0 else "W"
                tile_name = f"{ns}{abs(lat):02d}{ew}{abs(lon):03d}"
                tiles.append((lat, lon, tile_name))
        
        # Download tiles and merge them
        tile_paths = []
        for lat, lon, tile_name in tiles:
            # AWS SRTM URL pattern
            url = f"https://elevation-tiles-prod.s3.amazonaws.com/geotiff/{tile_name}.tif"
            tile_path = output_path.parent / f"srtm_{tile_name}.tif"
            
            try:
                urllib.request.urlretrieve(url, tile_path)
                if tile_path.exists() and tile_path.stat().st_size > 0:
                    tile_paths.append(tile_path)
            except Exception:
                # Tile might not exist, skip
                continue
        
        if not tile_paths:
            raise RuntimeError("No SRTM tiles found for the specified area")
        
        # Merge tiles
        if len(tile_paths) == 1:
            # Single tile, just copy
            import shutil
            shutil.copy(tile_paths[0], output_path)
        else:
            # Multiple tiles, merge them
            src_files = [rasterio.open(tile) for tile in tile_paths]
            mosaic, out_trans = merge(src_files)
            
            out_meta = src_files[0].meta.copy()
            out_meta.update({
                "driver": "GTiff",
                "height": mosaic.shape[1],
                "width": mosaic.shape[2],
                "transform": out_trans,
            })
            
            with rasterio.open(output_path, "w", **out_meta) as dest:
                dest.write(mosaic)
            
            for src in src_files:
                src.close()
        
        # Clean up tile files
        for tile_path in tile_paths:
            try:
                tile_path.unlink()
            except Exception:
                pass

    def _download_aw3d30_cdse(self, aoi_geojson: dict, output_path: Path) -> None:
        """Download AW3D30 DEM using CDSE Processing API."""
        bbox = self._geojson_to_bbox(aoi_geojson)
        
        evalscript = """
//VERSION=3
function setup() {
    return {
        input: [{
            bands: ["DEM"],
            units: "DN"
        }],
        output: {
            id: "default",
            bands: 1,
            sampleType: "FLOAT32"
        }
    };
}

function evaluatePixel(sample) {
    return [sample.DEM];
}
"""
        
        process_url = f"{self.base_url}/api/v1/process"
        process_payload = {
            "input": {
                "bounds": {
                    "bbox": list(bbox),
                    "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}
                },
                "data": [{
                    "type": "dem"
                }]
            },
            "output": {
                "width": 512,
                "height": 512,
                "responses": [{
                    "identifier": "default",
                    "format": {"type": "image/tiff"}
                }]
            },
            "evalscript": evalscript
        }
        
        req = urllib.request.Request(
            process_url,
            data=json.dumps(process_payload).encode(),
            headers=self.headers,
            method="POST"
        )
        
        with urllib.request.urlopen(req) as response:
            image_data = response.read()
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(image_data)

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
            pass

