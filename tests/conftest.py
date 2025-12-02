"""
Pytest configuration and fixtures for testing.
"""
import pytest
import os
import sys

# Add src to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


@pytest.fixture
def mock_redis():
    """Mock Redis client for testing."""
    from unittest.mock import Mock
    return Mock()


@pytest.fixture
def sample_config():
    """Sample crawler configuration for testing."""
    return {
        "url": "https://example.com",
        "max_depth": 2,
        "timeout": 30000
    }


@pytest.fixture
def sample_prompt():
    """Sample extraction prompt for testing."""
    return "Extract all product information from the page."
