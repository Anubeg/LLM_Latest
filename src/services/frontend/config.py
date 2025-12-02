"""
Frontend configuration - Shared constants and configurations.
Contains brand definitions and other frontend-wide settings.
"""
import os

# Get the base path for config/prompt files
# In Docker, files are mounted at /app, so we use absolute path
BASE_APP_DIR = "/app"

# Configuration for the FastAPI backend
# Detect environment and set appropriate API URL
if os.getenv("DOCKER_ENV"):
    # Running inside Docker container
    API_URL = "http://api:8000"
else:
    # Running locally - allow user to set custom API URL or use localhost
    API_URL = os.getenv("API_URL", "http://localhost:8000")

# Define available brands and their default config/prompt files
BRANDS = {
    "Misumi": {
        "developer_config": os.path.join(BASE_APP_DIR, "config", "crawler", "developer_config_misumi.yaml"),
        "prompt": os.path.join(BASE_APP_DIR, "config", "prompts", "default_prompt_misumi.yaml"),
    },
    "NSK": {
        "developer_config": os.path.join(BASE_APP_DIR, "config", "crawler", "developer_config_nsk.yaml"),
        "prompt": os.path.join(BASE_APP_DIR, "config", "prompts", "default_prompt_nsk.yaml"),
    },
    "NBK": {
        "developer_config": os.path.join(BASE_APP_DIR, "config", "crawler", "developer_config_nbk.yaml"),
        "prompt": os.path.join(BASE_APP_DIR, "config", "prompts", "default_prompt_nbk.yaml"),
    },
    "TAKIGEN": {
        "developer_config": os.path.join(BASE_APP_DIR, "config", "crawler", "developer_config_takigen.yaml"),
        "prompt": os.path.join(BASE_APP_DIR, "config", "prompts", "default_prompt_takigen.yaml"),
    },
    "MYSAMICK": {
        "developer_config": os.path.join(BASE_APP_DIR, "config", "crawler", "developer_config_mysamick.yaml"),
        "prompt": os.path.join(BASE_APP_DIR, "config", "prompts", "default_prompt_mysamick.yaml"),
    },
}
