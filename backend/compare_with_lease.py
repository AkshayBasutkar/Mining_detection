from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import geopandas as gpd
import pandas as pd
from shapely.geometry import shape

from .config import settings


@dataclass
class AnalysisSummary:
    comparison: gpd.GeoDataFrame
    summary_stats: Dict[str, float]
    export_paths: Dict[str, Path]


class IllegalMiningAnalyzer:
    def __init__(
        self,
        buffer_meters: float = settings.BUFFER_TOLERANCE_M,
        tolerance_ha: float = settings.OUTSIDE_TOLERANCE_HA,
    ) -> None:
        self.buffer_meters = buffer_meters
        self.tolerance_ha = tolerance_ha

    def read_lease(self, path: Path) -> gpd.GeoDataFrame:
        # Handle case where path.suffix might be None
        suffix = path.suffix.lower() if path.suffix else ""
        if suffix in {".json", ".geojson"}:
            data = json.loads(path.read_text())
            
            # Handle different GeoJSON formats
            if isinstance(data, dict):
                if data.get("type") == "FeatureCollection":
                    # Standard FeatureCollection format
                    gdf = gpd.GeoDataFrame.from_features(data.get("features", []))
                elif data.get("type") == "Feature":
                    # Single Feature - wrap in list
                    gdf = gpd.GeoDataFrame.from_features([data])
                elif "coordinates" in data and "type" in data:
                    # Geometry object - convert to Feature
                    feature = {"type": "Feature", "geometry": data, "properties": {}}
                    gdf = gpd.GeoDataFrame.from_features([feature])
                else:
                    # Try to read as-is (might be a different format)
                    gdf = gpd.GeoDataFrame.from_features(data.get("features", []))
            elif isinstance(data, list):
                # Array of features
                gdf = gpd.GeoDataFrame.from_features(data)
            else:
                raise ValueError(f"Unsupported GeoJSON format in {path}")
        else:
            gdf = gpd.read_file(path)
        
        if gdf.crs is None:
            gdf = gdf.set_crs("EPSG:4326")
        return gdf

    def _classify(self, outside_area_ha: float, overlap_pct: float) -> str:
        if outside_area_ha <= self.tolerance_ha:
            return "legal"
        if overlap_pct >= 80:
            return "mixed"
        return "illegal"

    def _confidence(self, total_area_ha: float, overlap_pct: float, leases: int) -> float:
        if overlap_pct >= 95:
            base = 0.95
        elif overlap_pct >= 80:
            base = 0.85
        elif overlap_pct >= 50:
            base = 0.7
        else:
            base = 0.6
        if total_area_ha >= 10:
            area_factor = 1.0
        elif total_area_ha >= 1:
            area_factor = 0.9
        else:
            area_factor = 0.8
        lease_factor = 1.0 if leases == 1 else 0.9 if leases > 1 else 0.8
        return round(min(1.0, max(0.0, base * area_factor * lease_factor)), 2)

    def compare(
        self,
        detected: gpd.GeoDataFrame,
        leases: gpd.GeoDataFrame,
        work_dir: Path,
    ) -> AnalysisSummary:
        detected = detected.to_crs("EPSG:3857")
        leases = leases.to_crs("EPSG:3857")
        lease_union = leases.unary_union.buffer(self.buffer_meters)

        records: List[Dict] = []
        for _, row in detected.iterrows():
            geom = row.geometry
            total_area_m2 = geom.area
            total_area_ha = total_area_m2 / 10_000
            inside_geom = geom.intersection(lease_union)
            outside_geom = geom.difference(lease_union)
            inside_area_ha = inside_geom.area / 10_000
            outside_area_ha = outside_geom.area / 10_000
            overlap_pct = (inside_area_ha / total_area_ha * 100) if total_area_ha else 0

            overlapping = []
            for _, lease_row in leases.iterrows():
                if not geom.intersects(lease_row.geometry):
                    continue
                overlap_area = geom.intersection(lease_row.geometry).area / 10_000
                overlapping.append(
                    {
                        "lease_id": lease_row.get("lease_id", "lease"),
                        "lease_name": lease_row.get("lease_name", "lease"),
                        "overlap_area_ha": round(overlap_area, 3),
                    }
                )
            status = self._classify(outside_area_ha, overlap_pct)
            record = {
                "geometry": geom,
                "mining_id": row.get("mining_id"),
                "total_area_ha": round(total_area_ha, 3),
                "inside_area_ha": round(inside_area_ha, 3),
                "outside_area_ha": round(outside_area_ha, 3),
                "overlap_pct": round(overlap_pct, 2),
                "status": status,
                "confidence": self._confidence(total_area_ha, overlap_pct, len(overlapping)),
                "overlapping_leases": overlapping,
            }
            records.append(record)

        comparison = gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:3857")
        summary = self._summaries(comparison)
        exports = self._export_results(comparison, work_dir)
        return AnalysisSummary(comparison=comparison, summary_stats=summary, export_paths=exports)

    def _summaries(self, comparison: gpd.GeoDataFrame) -> Dict[str, float]:
        total = len(comparison)
        legal = int((comparison["status"] == "legal").sum())
        mixed = int((comparison["status"] == "mixed").sum())
        illegal = int((comparison["status"] == "illegal").sum())
        total_area = float(comparison["total_area_ha"].sum())
        violation = float(comparison["outside_area_ha"].sum())
        compliance_rate = (legal / total * 100) if total else 0
        violation_rate = (violation / total_area * 100) if total_area else 0
        return {
            "total_polygons": float(total),
            "legal_count": float(legal),
            "mixed_count": float(mixed),
            "illegal_count": float(illegal),
            "total_area_ha": round(total_area, 2),
            "violation_rate": round(violation_rate, 2),
            "compliance_rate": round(compliance_rate, 2),
        }

    def _export_results(self, comparison: gpd.GeoDataFrame, work_dir: Path) -> Dict[str, Path]:
        exports: Dict[str, Path] = {}
        geojson_path = work_dir / "exports" / "comparison.geojson"
        comparison.to_crs("EPSG:4326").to_file(geojson_path, driver="GeoJSON")
        exports["geojson"] = geojson_path

        csv_path = work_dir / "exports" / "summary.csv"
        pd.DataFrame(comparison.drop(columns="geometry")).to_csv(csv_path, index=False)
        exports["csv"] = csv_path
        return exports


