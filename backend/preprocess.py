from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Tuple

import numpy as np
import rasterio
from rasterio import warp
from rasterio.enums import Resampling
from rasterio.mask import mask
from scipy.interpolate import griddata


class Preprocessor:
    """Raster preprocessing utilities: reprojection, clipping, normalization."""

    def __init__(self, min_percentile: float = 2.0, max_percentile: float = 98.0) -> None:
        self.min_percentile = min_percentile
        self.max_percentile = max_percentile

    def reproject_to_4326(self, raster_path: Path, dst_path: Path) -> Path:
        """Reproject raster to EPSG:4326 as per workflow specification."""
        with rasterio.open(raster_path) as src:
            if src.crs and src.crs.to_string() == "EPSG:4326":
                # Already in EPSG:4326, just copy
                shutil.copy(raster_path, dst_path)
                return dst_path
            
            dst_crs = "EPSG:4326"
            dst_meta = src.meta.copy()
            dst_meta.update({"crs": dst_crs})
            
            # Calculate output dimensions
            dst_transform, dst_width, dst_height = warp.calculate_default_transform(
                src.crs, dst_crs, src.width, src.height, *src.bounds
            )
            dst_meta.update({
                "transform": dst_transform,
                "width": dst_width,
                "height": dst_height,
            })
            
            with rasterio.open(dst_path, "w", **dst_meta) as dst:
                for i in range(1, src.count + 1):
                    warp.reproject(
                        source=rasterio.band(src, i),
                        destination=rasterio.band(dst, i),
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        resampling=Resampling.bilinear,
                    )
        return dst_path

    def clip_to_aoi(self, raster_path: Path, aoi_geojson: dict, dst_path: Path) -> Path:
        """Clip raster to exact AOI bounds."""
        # Normalize GeoJSON (extract geometry from FeatureCollection if needed)
        geom_type = aoi_geojson.get("type", "").upper()
        if geom_type == "FEATURECOLLECTION":
            features = aoi_geojson.get("features", [])
            if features and "geometry" in features[0]:
                geom_json = features[0]["geometry"]
            else:
                raise ValueError("FeatureCollection has no valid features with geometry")
        elif geom_type == "FEATURE":
            geom_json = aoi_geojson.get("geometry", aoi_geojson)
        else:
            geom_json = aoi_geojson
        
        with rasterio.open(raster_path) as src:
            geom_json = json.loads(json.dumps(geom_json))
            out_image, out_transform = mask(
                src, [geom_json], crop=True, nodata=src.nodata, filled=True
            )
            out_meta = src.meta.copy()
            out_meta.update(
                {
                    "driver": "GTiff",
                    "height": out_image.shape[1],
                    "width": out_image.shape[2],
                    "transform": out_transform,
                }
            )
            with rasterio.open(dst_path, "w", **out_meta) as dest:
                dest.write(out_image)
        return dst_path

    def normalize_bands(self, raster_path: Path, dst_path: Path) -> Path:
        with rasterio.open(raster_path) as src:
            data = src.read().astype(np.float32)
            nodata = src.nodata
            normalized = np.zeros_like(data, dtype=np.float32)

            for band_idx in range(data.shape[0]):
                band = data[band_idx]
                valid_mask = band != nodata if nodata is not None else np.ones_like(band, dtype=bool)
                if not np.any(valid_mask):
                    continue
                band_min = np.percentile(band[valid_mask], self.min_percentile)
                band_max = np.percentile(band[valid_mask], self.max_percentile)
                if band_max > band_min:
                    scaled = (band - band_min) / (band_max - band_min)
                else:
                    scaled = band
                scaled = np.clip(scaled, 0.0, 1.0)
                normalized[band_idx] = scaled

            meta = src.meta.copy()
            meta.update(dtype=rasterio.float32)
            with rasterio.open(dst_path, "w", **meta) as dest:
                dest.write(normalized)
        return dst_path

    def fill_dem_voids(self, dem_path: Path, dst_path: Path) -> Path:
        """Fill DEM voids using interpolation. Always creates output file."""
        with rasterio.open(dem_path) as src:
            data = src.read(1).astype(np.float32)
            nodata = src.nodata
            
            # Always create output file, even if no filling needed
            if nodata is None:
                # No nodata value, just copy the data to output
                meta = src.meta.copy()
                meta.update(dtype=rasterio.float32, nodata=None)
                with rasterio.open(dst_path, "w", **meta) as dest:
                    dest.write(data.astype(np.float32), 1)
                return dst_path

            valid_mask = data != nodata
            if valid_mask.all():
                # All data is valid, no voids to fill - just copy to output
                meta = src.meta.copy()
                meta.update(dtype=rasterio.float32, nodata=None)
                with rasterio.open(dst_path, "w", **meta) as dest:
                    dest.write(data.astype(np.float32), 1)
                return dst_path

            # There are voids, fill them using interpolation
            y, x = np.indices(data.shape)
            points = np.column_stack((x[valid_mask], y[valid_mask]))
            values = data[valid_mask]
            missing_points = np.column_stack((x[~valid_mask], y[~valid_mask]))

            filled = data.copy()
            interpolated = griddata(points, values, missing_points, method="linear")
            if np.isnan(interpolated).any():
                # Fallback to nearest neighbor for any remaining NaN values
                nn = griddata(points, values, missing_points, method="nearest")
                interpolated = np.where(np.isnan(interpolated), nn, interpolated)
            filled[~valid_mask] = interpolated

            meta = src.meta.copy()
            meta.update(dtype=rasterio.float32, nodata=None)
            with rasterio.open(dst_path, "w", **meta) as dest:
                dest.write(filled, 1)
        return dst_path

    def align_rasters(
        self,
        reference_path: Path,
        target_path: Path,
        dst_path: Path,
        resampling: Resampling = Resampling.bilinear,
    ) -> Path:
        with rasterio.open(reference_path) as ref, rasterio.open(target_path) as target:
            meta = target.meta.copy()
            meta.update(
                {
                    "height": ref.height,
                    "width": ref.width,
                    "transform": ref.transform,
                    "crs": ref.crs,
                }
            )
            with rasterio.open(dst_path, "w", **meta) as dest:
                for band_index in range(1, target.count + 1):
                    warp.reproject(
                        source=rasterio.band(target, band_index),
                        destination=rasterio.band(dest, band_index),
                        src_transform=target.transform,
                        src_crs=target.crs,
                        dst_transform=ref.transform,
                        dst_crs=ref.crs,
                        resampling=resampling,
                    )
        return dst_path

    def prepare_imagery(
        self, imagery_path: Path, aoi_geojson: dict, work_dir: Path
    ) -> Tuple[Path, Path]:
        """Prepare imagery: reproject → clip → normalize (matching workflow spec)."""
        reprojected = work_dir / "imagery_reprojected.tif"
        clipped = work_dir / "imagery_clipped.tif"
        normalized = work_dir / "imagery_normalized.tif"
        self.reproject_to_4326(imagery_path, reprojected)
        self.clip_to_aoi(reprojected, aoi_geojson, clipped)
        self.normalize_bands(clipped, normalized)
        return clipped, normalized

    def prepare_dem(self, dem_path: Path, aoi_geojson: dict, work_dir: Path) -> Path:
        """Prepare DEM: reproject → clip → fill voids (matching workflow spec)."""
        reprojected = work_dir / "dem_reprojected.tif"
        clipped = work_dir / "dem_clipped.tif"
        filled = work_dir / "dem_filled.tif"
        self.reproject_to_4326(dem_path, reprojected)
        self.clip_to_aoi(reprojected, aoi_geojson, clipped)
        self.fill_dem_voids(clipped, filled)
        return filled


