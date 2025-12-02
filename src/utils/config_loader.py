"""
Configuration loading and validation utilities.
"""

import logging
import os
import yaml
from logging.handlers import RotatingFileHandler

def load_config(config_name: str) -> dict:
    """Loads a YAML configuration file.

    Args:
        config_name: The name of the configuration file (without .yaml extension).

    Returns:
        The configuration data.

    Raises:
        FileNotFoundError: If the configuration file is not found.
    """
    config_path = os.path.join("config", "crawler", f"{config_name}.yaml")
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file not found at: {config_path}")
    
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def setup_logging(config_name: str, log_dir: str) -> logging.Logger:
    """Sets up logging for the application.

    Args:
        config_name: The name of the configuration being used.
        log_dir: The directory to store log files.

    Returns:
        The configured logger instance.
    """
    os.makedirs(log_dir, exist_ok=True)
    log_filename = os.path.join(log_dir, f"{config_name}.log")

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    # Create handlers
    console_handler = logging.StreamHandler()
    file_handler = RotatingFileHandler(
        log_filename, maxBytes=10 * 1024 * 1024, backupCount=5
    )

    # Create formatters and add it to handlers
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    console_handler.setFormatter(formatter)
    file_handler.setFormatter(formatter)

    # Add handlers to the logger
    if not logger.handlers:
        logger.addHandler(console_handler)
        logger.addHandler(file_handler)

    return logger
