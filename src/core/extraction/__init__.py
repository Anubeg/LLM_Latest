"""
LLM Module
Handles data extraction using OpenAI API.
"""

from .extractor import get_openai_client, extract_structured_data

__all__ = [
    'get_openai_client',
    'extract_structured_data',
]
