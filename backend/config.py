import os
from pathlib import Path


class Settings:
    """Central configuration shared across modules."""

    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    TEMP_DIR = PROJECT_ROOT / "temp_jobs"
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    # File constraints
    MAX_RASTER_SIZE_MB = float(os.getenv("MAX_RASTER_SIZE_MB", 900))
    MAX_VECTOR_SIZE_MB = float(os.getenv("MAX_VECTOR_SIZE_MB", 200))

    # Detection defaults
    MIN_POLYGON_AREA_HA = float(os.getenv("MIN_POLYGON_AREA_HA", 0.001))
    BUFFER_TOLERANCE_M = float(os.getenv("BUFFER_TOLERANCE_M", 10))
    OUTSIDE_TOLERANCE_HA = float(os.getenv("OUTSIDE_TOLERANCE_HA", 0.01))
    
    # Copernicus Data Space Ecosystem (CDSE) configuration
    CDSE_EMAIL = os.getenv("CDSE_EMAIL", None)
    CDSE_PASSWORD = os.getenv("CDSE_PASSWORD", None)
    CDSE_MAX_CLOUD_COVER = float(os.getenv("CDSE_MAX_CLOUD_COVER", 20.0))
    CDSE_DEM_SOURCE = os.getenv("CDSE_DEM_SOURCE", "SRTM")


settings = Settings()

