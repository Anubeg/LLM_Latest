import pytest
import os
import sys
from importlib import reload, import_module
from unittest.mock import patch

# Define the import path for the Celery configuration file
CELERY_MODULE_PATH = 'src.services.worker.celery_app'

# --- Fixtures for Setup/Teardown ---

@pytest.fixture
def clean_celery_app_import(monkeypatch):
    """
    Cleans up environment variables and forces a fresh import of celery_app.py
    to ensure configuration runs correctly in each test scope.
    """
    
    # 1. Clean up environment variables before the test runs (safety first)
    monkeypatch.delenv("USE_REDIS", raising=False)
    monkeypatch.delenv("REDIS_HOST", raising=False)
    monkeypatch.delenv("REDIS_PORT", raising=False)

    # 2. Clear the module from cache if it was already loaded (crucial for configuration tests)
    if CELERY_MODULE_PATH in sys.modules:
        del sys.modules[CELERY_MODULE_PATH]
    
    # 3. Yield control to the test function
    yield
    
    # 4. Cleanup: Ensure module is cleared from cache after the test
    if CELERY_MODULE_PATH in sys.modules:
        del sys.modules[CELERY_MODULE_PATH]

# --- Test Cases ---

def test_celery_app_initial_attributes(clean_celery_app_import):
    """Verify the Celery app instance is initialized with the correct main name."""
    # Since the module is cleaned, we import it fresh
    from src.services.worker.celery_app import celery_app
    
    assert celery_app.main == 'worker'
    assert 'src.services.worker.tasks' in celery_app.conf.include


def test_synchronous_mode_configuration(monkeypatch, clean_celery_app_import):
    """
    Test configuration when USE_REDIS is 'false'.
    Should use task_always_eager=True and have no broker/backend URL.
    """
    
    # Setup: Set environment variable for synchronous mode
    monkeypatch.setenv("USE_REDIS", "false")
    
    # Import the module to run the configuration logic
    from src.services.worker.celery_app import celery_app
    
    # 1. Assert synchronous execution settings
    assert celery_app.conf.task_always_eager is True
    assert celery_app.conf.task_eager_propagates is True
    assert celery_app.conf.task_track_started is True
    
    # 2. Assert broker/backend URLs are None
    assert celery_app.conf.broker_url is None
    assert celery_app.conf.result_backend is None


def test_asynchronous_mode_default_host_configuration(monkeypatch, clean_celery_app_import):
    """
    Test configuration when USE_REDIS is 'true' but REDIS_HOST/REDIS_PORT are not set.
    Should use default values (localhost:6379).
    """
    
    EXPECTED_URL = "redis://localhost:6379/0"

    # Setup: Set USE_REDIS to true, ensure host/port are unset
    monkeypatch.setenv("USE_REDIS", "true")
    monkeypatch.delenv("REDIS_HOST", raising=False)
    monkeypatch.delenv("REDIS_PORT", raising=False)
    
    # Import the module
    from src.services.worker.celery_app import celery_app
    
    # 1. Assert broker URL uses defaults
    assert celery_app.conf.broker_url == EXPECTED_URL
    assert celery_app.conf.result_backend == EXPECTED_URL
    
    # 2. Assert asynchronous execution settings
    assert celery_app.conf.task_track_started is True
    # The eager settings should be absent or False in async mode
    assert 'task_always_eager' not in celery_app.conf or celery_app.conf.task_always_eager is False


def test_asynchronous_mode_custom_host_configuration(monkeypatch, clean_celery_app_import):
    """
    Test configuration when USE_REDIS is 'true' with custom host and port.
    """
    
    CUSTOM_HOST = "custom-redis-server"
    CUSTOM_PORT = "6380"
    EXPECTED_URL = f"redis://{CUSTOM_HOST}:{CUSTOM_PORT}/0"
    
    # Setup: Set environment variables for asynchronous mode and custom details
    monkeypatch.setenv("USE_REDIS", "true")
    monkeypatch.setenv("REDIS_HOST", CUSTOM_HOST)
    monkeypatch.setenv("REDIS_PORT", CUSTOM_PORT)
    
    # Import the module
    from src.services.worker.celery_app import celery_app
    
    # 1. Assert broker is configured correctly
    assert celery_app.conf.broker_url == EXPECTED_URL
    assert celery_app.conf.result_backend == EXPECTED_URL
    
    # 2. Assert asynchronous execution settings
    assert celery_app.conf.task_track_started is True