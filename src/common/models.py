"""
This module defines the Pydantic models for configuration validation.
"""
from typing import Any, Dict
from pydantic import BaseModel, Field


# ============================================================================
# BROWSER AND CRAWLER CONFIGURATION
# ============================================================================

class Viewport(BaseModel):
    """Browser viewport configuration."""
    
    width: int = 1440
    height: int = 900

class BrowserConfig(BaseModel):
    """Browser configuration settings."""

    headless: bool = False
    user_agent_mode: str = "random"
    java_script_enabled: bool = True
    viewport: Viewport = Field(default_factory=lambda: Viewport())


class IOConfig(BaseModel):
    """Input/output configuration."""

    input_csv_path: str = ""
    output_folder: str = ""


class CrawlerConfig(BaseModel):
    """General crawler settings."""

    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    io: IOConfig = Field(default_factory=IOConfig)


class Selectors(BaseModel):
    """CSS selectors for page elements."""

    initial_tab_click: str
    content_element: str
    next_button: str


class JavaScript(BaseModel):
    """JavaScript code snippets for browser interaction."""

    initial_tab_click_js: str
    next_button_click_js: str


class Timing(BaseModel):
    """Timing and delay configuration."""

    page_timeout_ms: int = 50000
    wait_for_timeout_ms: int = 50000
    scroll_delay_sec: float = 0.3
    delay_after_initial_click: float = 12.0
    delay_after_next_click: float = 5.0


class WebsiteConfig(BaseModel):
    """Website-specific configuration."""

    base_url: str
    selectors: Selectors
    javascript: JavaScript
    timing: Timing


class NewCrawlerConfig(BaseModel):
    """
    New consolidated crawler configuration schema.
    Used by the consolidated crawler in crawler.core
    """

    crawler: CrawlerConfig
    website: WebsiteConfig


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================


def validate_config(config_data: Dict[str, Any]) -> NewCrawlerConfig:
    """
    Validate configuration data against the new schema.

    Args:
        config_data: Dictionary containing configuration

    Returns:
        NewCrawlerConfig: Validated configuration object

    Raises:
        ValidationError: If configuration is invalid
    """
    return NewCrawlerConfig(**config_data)
