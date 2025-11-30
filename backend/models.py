from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field


class AOI(BaseModel):
    """User supplied area of interest definition."""

    geojson: dict = Field(
        ...,
        description="Polygon or multipolygon GeoJSON describing the area of interest.",
    )


class UploadMetadata(BaseModel):
    """Metadata persisted for uploaded files."""

    file_id: str
    filename: str
    path: Path
    media_type: Literal["raster", "vector"]
    bands: Optional[list[str]] = None
    crs: Optional[str] = None


class DetectionRequest(BaseModel):
    """Payload accepted by /api/detect."""

    job_name: Optional[str] = Field(None, description="Friendly label supplied by user.")
    start_date: date
    end_date: date
    aoi: AOI
    auto_download: bool = Field(
        False,
        description="If True, automatically download satellite imagery and DEM from Google Earth Engine. "
        "If False, requires manual file uploads via raster_file_id and dem_file_id.",
    )
    raster_file_id: Optional[str] = Field(
        None,
        description="Identifier returned by /api/upload-raster. Required if auto_download=False.",
    )
    dem_file_id: Optional[str] = Field(
        None,
        description="Identifier returned by /api/upload-raster for DEM. Required if auto_download=False.",
    )
    lease_file_id: str = Field(..., description="Identifier returned by /api/upload-lease")
    optional_sar_file_id: Optional[str] = Field(
        None, description="Identifier for optional Sentinel-1 style upload."
    )
    buffer_meters: float = Field(10.0, ge=0, le=100, description="Lease buffer in meters.")
    max_cloud_cover: float = Field(
        20.0,
        ge=0,
        le=100,
        description="Maximum cloud cover percentage for Sentinel-2 images (only used if auto_download=True).",
    )
    dem_source: Literal["SRTM", "AW3D30"] = Field(
        "SRTM",
        description="DEM source to use for automated download (only used if auto_download=True). SRTM or AW3D30 (ALOS).",
    )


class JobStatus(BaseModel):
    job_id: str
    status: Literal["processing", "completed", "failed"]
    message: Optional[str] = None
    progress: int = Field(0, ge=0, le=100)
    results: Optional[dict] = None


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    message: str


class HealthResponse(BaseModel):
    api: str
    status: str
    modules: dict

