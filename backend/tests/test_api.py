"""Basic API endpoint tests."""

import pytest
from fastapi.testclient import TestClient

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.app import app

client = TestClient(app)


def test_health_endpoint():
    """Test that health check endpoint works."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "modules" in data


def test_demo_endpoints():
    """Test that demo endpoints return valid GeoJSON."""
    # Test mining boundaries endpoint
    response = client.get("/api/mining-boundaries")
    assert response.status_code == 200
    data = response.json()
    assert "type" in data
    assert data["type"] == "FeatureCollection"
    
    # Test satellite data endpoint
    response = client.get("/api/satellite-data")
    assert response.status_code == 200
    data = response.json()
    assert "type" in data
    assert data["type"] == "FeatureCollection"


def test_upload_endpoints_require_files():
    """Test that upload endpoints require file uploads."""
    # Test raster upload without file
    response = client.post("/api/upload-raster?raster_type=imagery")
    assert response.status_code == 422  # Validation error
    
    # Test lease upload without file
    response = client.post("/api/upload-lease")
    assert response.status_code == 422  # Validation error

