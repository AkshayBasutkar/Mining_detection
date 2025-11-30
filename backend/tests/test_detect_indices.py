"""Unit tests for mining detection module."""

import numpy as np
import pytest
from pathlib import Path

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.detect_indices import MiningDetector


def test_spectral_indices_calculation():
    """Test that spectral indices are calculated correctly."""
    detector = MiningDetector()
    
    # Create mock band data
    bands = {
        "b2": np.array([[0.1, 0.2], [0.3, 0.4]]),  # Blue
        "b3": np.array([[0.15, 0.25], [0.35, 0.45]]),  # Green
        "b4": np.array([[0.2, 0.3], [0.4, 0.5]]),  # Red
        "b8": np.array([[0.5, 0.6], [0.7, 0.8]]),  # NIR
        "b11": np.array([[0.3, 0.4], [0.5, 0.6]]),  # SWIR1
        "b12": np.array([[0.25, 0.35], [0.45, 0.55]]),  # SWIR2
    }
    
    indices = detector._indices(bands)
    
    # Verify all indices are present
    assert "ndvi" in indices
    assert "bsi" in indices
    assert "ndbi" in indices
    assert "ndwi" in indices
    assert "savi" in indices
    assert "evi" in indices
    assert "nbr" in indices
    
    # Verify NDVI calculation (NIR - Red) / (NIR + Red)
    expected_ndvi = (bands["b8"] - bands["b4"]) / (bands["b8"] + bands["b4"] + detector.epsilon)
    np.testing.assert_array_almost_equal(indices["ndvi"], expected_ndvi, decimal=5)


def test_mining_mask_generation():
    """Test that mining mask is generated with correct thresholds."""
    detector = MiningDetector()
    
    # Create indices that should trigger mining detection
    indices = {
        "ndvi": np.array([[0.1, 0.15], [0.2, 0.25]]),  # Low vegetation
        "bsi": np.array([[0.4, 0.5], [0.35, 0.45]]),  # High bare soil
        "ndbi": np.array([[0.2, 0.25], [0.15, 0.2]]),  # High built-up
        "ndwi": np.array([[0.1, 0.15], [0.2, 0.25]]),  # Low water
        "savi": np.array([[0.05, 0.08], [0.1, 0.12]]),  # Low SAVI
        "evi": np.array([[0.05, 0.08], [0.1, 0.12]]),  # Low EVI
        "nbr": np.array([[0.05, 0.08], [0.1, 0.12]]),  # Low NBR
    }
    
    mask = detector._generate_mask(indices)
    
    # Should be binary (0 or 1)
    assert mask.dtype == np.uint8
    assert np.all((mask == 0) | (mask == 1))


def test_mask_cleaning():
    """Test that morphological operations clean the mask."""
    detector = MiningDetector()
    
    # Create a noisy mask with small objects
    noisy_mask = np.zeros((10, 10), dtype=np.uint8)
    noisy_mask[2:4, 2:4] = 1  # Small object
    noisy_mask[6:9, 6:9] = 1  # Larger object
    
    cleaned = detector._clean_mask(noisy_mask)
    
    # Should still be binary
    assert cleaned.dtype == np.uint8
    assert np.all((cleaned == 0) | (cleaned == 1))
    
    # Small objects should be removed (min_size=50 pixels)
    # The 2x2 object (4 pixels) should be removed
    assert cleaned[2:4, 2:4].sum() == 0

