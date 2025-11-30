from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
from skimage.morphology import (
    binary_closing,
    binary_dilation,
    binary_erosion,
    binary_opening,
    remove_small_objects,
)

from .config import settings


@dataclass
class DetectionResult:
    mask_path: Path
    polygons: gpd.GeoDataFrame


class MiningDetector:
    """Calculates spectral indices, thresholds, and polygonizes mining areas."""

    def __init__(self) -> None:
        self.epsilon = 1e-8

    def _read_bands(self, raster_path: Path) -> Dict[str, np.ndarray]:
        """Read bands from raster, mapping by description or by expected index order.
        
        Expected band order (when descriptions are missing): B2, B3, B4, B8, B11, B12
        """
        # Expected band order for Sentinel-2 (when descriptions are missing)
        expected_bands = ["b2", "b3", "b4", "b8", "b11", "b12"]
        
        with rasterio.open(raster_path) as src:
            data = {}
            for idx in range(1, src.count + 1):
                # Try to get band description
                desc = None
                if src.descriptions and idx - 1 < len(src.descriptions) and src.descriptions[idx - 1] is not None:
                    desc = src.descriptions[idx - 1]
                
                # Map to expected band name
                if desc:
                    # Use description if available (case-insensitive)
                    band_name = desc.lower()
                elif idx <= len(expected_bands):
                    # Map by index position (for GEE downloads without descriptions)
                    band_name = expected_bands[idx - 1]
                else:
                    # Fallback to generic name
                    band_name = f"band_{idx}"
                
                data[band_name] = src.read(idx).astype(np.float32)
            
            self.transform = src.transform
            self.crs = src.crs
        
        # Validate required bands are present
        required = ["b2", "b3", "b4", "b8", "b11", "b12"]
        missing = [band for band in required if band not in data]
        if missing:
            found_bands = sorted(data.keys())
            raise ValueError(
                f"Imagery missing required bands: {', '.join(missing)}. "
                f"Found bands: {', '.join(found_bands)}. "
                f"Expected {len(required)} bands in order: {', '.join(required)}"
            )
        return data

    def _indices(self, bands: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        blue, green, red = bands["b2"], bands["b3"], bands["b4"]
        nir, swir1, swir2 = bands["b8"], bands["b11"], bands["b12"]
        ndvi = (nir - red) / (nir + red + self.epsilon)
        bsi = ((swir1 + red) - (nir + blue)) / (
            (swir1 + red) + (nir + blue) + self.epsilon
        )
        ndbi = (swir1 - nir) / (swir1 + nir + self.epsilon)
        ndwi = (green - nir) / (green + nir + self.epsilon)
        savi = ((nir - red) / (nir + red + 0.5)) * 1.5
        evi = 2.5 * ((nir - red) / (nir + 6 * red - 7.5 * blue + 1 + self.epsilon))
        nbr = (nir - swir2) / (nir + swir2 + self.epsilon)
        return {
            "ndvi": ndvi,
            "bsi": bsi,
            "ndbi": ndbi,
            "ndwi": ndwi,
            "savi": savi,
            "evi": evi,
            "nbr": nbr,
        }

    def _generate_mask(self, indices: Dict[str, np.ndarray]) -> np.ndarray:
        low_vegetation = indices["ndvi"] < 0.2
        high_bare_soil = indices["bsi"] > 0.3
        high_builtup = indices["ndbi"] > 0.1
        low_water = indices["ndwi"] < 0.2
        low_savi = indices["savi"] < 0.1
        low_evi = indices["evi"] < 0.1
        disturbed_nbr = indices["nbr"] < 0.1

        stack = np.stack(
            [
                low_vegetation,
                high_bare_soil,
                high_builtup,
                low_water,
                low_savi,
                low_evi,
                disturbed_nbr,
            ],
            axis=0,
        )
        mining_mask = np.sum(stack, axis=0) >= 4

        strong_signature = (
            (indices["ndvi"] < 0.15)
            & (indices["bsi"] > 0.4)
            & (indices["ndbi"] > 0.2)
        )
        return np.where(mining_mask | strong_signature, 1, 0).astype(np.uint8)

    def _clean_mask(self, mask: np.ndarray) -> np.ndarray:
        cleaned = remove_small_objects(mask.astype(bool), min_size=50)
        cleaned = binary_opening(cleaned, footprint=np.ones((3, 3)))
        cleaned = binary_closing(cleaned, footprint=np.ones((5, 5)))
        cleaned = binary_dilation(cleaned, footprint=np.ones((3, 3)))
        cleaned = binary_erosion(cleaned, footprint=np.ones((2, 2)))
        cleaned = remove_small_objects(cleaned, min_size=50)
        return cleaned.astype(np.uint8)

    def _polygonize(self, mask: np.ndarray) -> gpd.GeoDataFrame:
        features = []
        transform = self.transform
        for geom, value in shapes(mask, mask=mask.astype(bool), transform=transform):
            if value != 1:
                continue
            polygon = shape(geom)
            if polygon.is_empty or not polygon.is_valid:
                continue
            area_ha = (polygon.area * 111_000 * 111_000) / 10_000
            if area_ha < settings.MIN_POLYGON_AREA_HA:
                continue
            features.append(
                {
                    "geometry": polygon,
                    "area_ha": round(area_ha, 3),
                    "perimeter_m": round(polygon.length * 111_000, 1),
                    "compactness": round(
                        4 * np.pi * polygon.area / (polygon.length**2 + self.epsilon), 3
                    ),
                    "status": "unknown",
                    "mining_id": f"mining_{len(features)+1}",
                }
            )
        return gpd.GeoDataFrame(features, geometry="geometry", crs=self.crs)

    def detect(self, raster_path: Path, work_dir: Path) -> DetectionResult:
        bands = self._read_bands(raster_path)
        indices = self._indices(bands)
        mask = self._generate_mask(indices)
        cleaned = self._clean_mask(mask)
        mask_path = work_dir / "mining_mask.tif"
        with rasterio.open(raster_path) as src:
            meta = src.meta.copy()
            meta.update(count=1, dtype=rasterio.uint8)
            with rasterio.open(mask_path, "w", **meta) as dst:
                dst.write(cleaned, 1)
        polygons = self._polygonize(cleaned)
        return DetectionResult(mask_path=mask_path, polygons=polygons)


