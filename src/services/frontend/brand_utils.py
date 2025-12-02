"""
Utility functions for loading brand files (prompts and configs).
This module is separate to avoid circular imports.
"""
import os
import yaml
import streamlit as st
import logging

logger = logging.getLogger(__name__)


def load_brand_files(brand_name):
    """Loads the default prompt and developer config for a given brand.
    
    Args:
        brand_name: Name of the brand (e.g., "Misumi", "NSK")
    
    Returns:
        tuple: (raw_dev_config, raw_prompt, parsed_dev_config, parsed_prompt)
    """
    from src.services.frontend.config import BRANDS
    
    if brand_name not in BRANDS:
        st.error(f"Brand '{brand_name}' not found in configuration.")
        return "", "", {}, ""
    
    brand_config = BRANDS[brand_name]
    developer_config_path = brand_config["developer_config"]
    prompt_path = brand_config["prompt"]
    
    raw_developer_config_content = ""
    parsed_developer_config_content = {}
    if os.path.exists(developer_config_path):
        try:
            with open(developer_config_path, "r", encoding="utf-8") as f:
                raw_developer_config_content = f.read()
            parsed_developer_config_content = yaml.safe_load(raw_developer_config_content)
            if not parsed_developer_config_content:
                parsed_developer_config_content = {}
        except (yaml.YAMLError, Exception) as e:
            st.warning(f"Could not decode or read {developer_config_path}. Using empty config. Error: {e}")
            logger.exception(f"Could not decode or read {developer_config_path}")
    else:
        st.warning(f"Developer config file not found: {developer_config_path}. Using empty config.")

    raw_prompt_content = ""
    parsed_prompt_text = ""
    if os.path.exists(prompt_path):
        try:
            with open(prompt_path, "r", encoding="utf-8") as f:
                raw_prompt_content = f.read()
            # Load YAML format
            prompt_data = yaml.safe_load(raw_prompt_content)
            if prompt_data and "prompt_text" in prompt_data:
                parsed_prompt_text = prompt_data["prompt_text"]
        except (yaml.YAMLError, Exception) as e:
            st.warning(f"Could not decode or read {prompt_path}. Using empty prompt. Error: {e}")
            logger.exception(f"Could not decode or read {prompt_path}")
    else:
        st.warning(f"Prompt file not found: {prompt_path}. Using empty prompt.")

    return raw_developer_config_content, raw_prompt_content, parsed_developer_config_content, parsed_prompt_text
