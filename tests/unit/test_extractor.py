"""
Comprehensive pytest suite for LLM Data Extractor module.
Tests all functions, edge cases, and error handling scenarios.

File: tests/test_extractor.py
"""

import pytest
import json
import os
import tempfile
from unittest.mock import Mock, MagicMock, patch, mock_open, call
from pathlib import Path
import sys

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Correct import based on your folder structure
from src.core.extraction.extractor import (
    load_llm_config,
    get_openai_client,
    extract_structured_data
)


# ============================================================================
# Mock Classes
# ============================================================================

class MockAzureOpenAI:
    """Mock Azure OpenAI client"""
    def __init__(self, api_key=None, api_version=None, azure_endpoint=None):
        self.api_key = api_key
        self.api_version = api_version
        self.azure_endpoint = azure_endpoint
        self.chat = Mock()
        self.chat.completions = Mock()
        self.chat.completions.create = Mock()


class MockChoice:
    """Mock OpenAI response choice"""
    def __init__(self, content):
        self.message = Mock()
        self.message.content = content


class MockResponse:
    """Mock OpenAI response"""
    def __init__(self, content):
        self.choices = [MockChoice(content)]


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_config():
    """Fixture for mock LLM configuration"""
    return {
        'system_prompt': 'Extract data from HTML. Return valid JSON only.',
        'extraction_prompt': 'Please extract the following information from the HTML:',
        'output_schema': {
            'Brand': {'brand_name_original': 'string'},
            'Category': {'category_name_original': 'string'},
            'Partnumber': {'part_number': 'string'},
            'Image': {'image_alt': 'array', 'image_pass': 'array'},
            'Spec': 'array'
        },
        'extract_images': True,
        'combine_spec_columns': True
    }


@pytest.fixture
def sample_html():
    """Fixture for sample HTML content"""
    return """
    <html>
        <body>
            <h1>MISUMI Product</h1>
            <div class="brand">MISUMI</div>
            <div class="category">Fasteners</div>
            <div class="part-number">ABC-123-456</div>
        </body>
    </html>
    """


@pytest.fixture
def valid_extracted_data():
    """Fixture for valid extracted data structure"""
    return {
        'Brand': {
            'brand_name_original': 'MISUMI',
            'brand_name_common': 'MISUMI',
            'subsidiary_cd': 'MIS'
        },
        'Category': {
            'category_name_original': 'Fasteners',
            'category_name_common': 'Fasteners',
            'partnumber_rules': '',
            'series_name': ''
        },
        'Partnumber': {
            'part_number': 'ABC-123-456',
            'part_number_type': 'standard',
            'cad_url': '',
            'subsidiary_cd': '',
            'partnumber_rules': '',
            'series_name': ''
        },
        'Image': {
            'image_alt': ['Product Image'],
            'image_pass': ['/images/product.jpg']
        },
        'Spec': [
            {
                'spec_name': 'Material',
                'spec_value': 'Steel',
                'spec_type': 'Fixed'
            }
        ]
    }


@pytest.fixture
def temp_env_file():
    """Fixture for temporary environment file"""
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.properties') as f:
        f.write("# Azure OpenAI Configuration\n")
        f.write("AZURE_OPENAI_API_KEY=test-api-key-12345\n")
        f.write("AZURE_OPENAI_ENDPOINT=https://test.openai.azure.com/\n")
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup
    os.unlink(temp_path)


# ============================================================================
# Test Class: load_llm_config
# ============================================================================

class TestLoadLLMConfig:
    """Test load_llm_config function"""
    
    def test_load_config_default_misumi(self, mock_config):
        """Test loading config with default 'misumi' parameter"""
        with patch('src.core.extraction.extractor.get_config', return_value=mock_config) as mock_get_config:
            result = load_llm_config()
            
            mock_get_config.assert_called_once_with('misumi')
            assert result == mock_config
            assert 'system_prompt' in result
            assert 'extraction_prompt' in result
    
    def test_load_config_specific_website(self, mock_config):
        """Test loading config for specific website"""
        nsk_config = {**mock_config, 'website': 'nsk'}
        
        with patch('src.core.extraction.extractor.get_config', return_value=nsk_config) as mock_get_config:
            result = load_llm_config('nsk')
            
            mock_get_config.assert_called_once_with('nsk')
            assert result == nsk_config
    
    def test_load_config_custom_website(self, mock_config):
        """Test loading config for custom website identifier"""
        with patch('src.core.extraction.extractor.get_config', return_value=mock_config) as mock_get_config:
            result = load_llm_config('custom_site')
            
            mock_get_config.assert_called_once_with('custom_site')
            assert result == mock_config


# ============================================================================
# Test Class: get_openai_client
# ============================================================================

class TestGetOpenAIClient:
    """Test get_openai_client function"""
    
    def test_get_client_with_env_variables(self):
        """Test getting client when environment variables are set"""
        with patch.dict(os.environ, {
            'AZURE_OPENAI_API_KEY': 'test-key',
            'AZURE_OPENAI_ENDPOINT': 'https://test.openai.azure.com/'
        }):
            with patch('src.core.extraction.extractor.AzureOpenAI') as MockClient:
                client = get_openai_client()
                
                MockClient.assert_called_once_with(
                    api_key='test-key',
                    api_version='2025-01-01-preview',
                    azure_endpoint='https://test.openai.azure.com/'
                )
    
    def test_get_client_endpoint_with_deployment(self):
        """Test endpoint parsing when it contains deployment path"""
        endpoint = 'https://test.openai.azure.com/openai/deployments/gpt-4?api-version=2024-02-01'
        
        with patch.dict(os.environ, {
            'AZURE_OPENAI_API_KEY': 'test-key',
            'AZURE_OPENAI_ENDPOINT': endpoint
        }):
            with patch('src.core.extraction.extractor.AzureOpenAI') as MockClient:
                client = get_openai_client()
                
                # Should extract base URL before /openai/deployments/
                MockClient.assert_called_once()
                call_args = MockClient.call_args
                assert call_args[1]['api_key'] == 'test-key'
                assert call_args[1]['api_version'] == '2024-02-01'
                assert 'https://test.openai.azure.com/' in call_args[1]['azure_endpoint']
    
    def test_get_client_from_local_properties(self, temp_env_file):
        """Test getting client from env/local.properties file"""
        with patch.dict(os.environ, {}, clear=True):  # Clear env vars
            with patch('os.path.exists') as mock_exists:
                with patch('builtins.open', mock_open(read_data=(
                    "# Configuration\n"
                    "AZURE_OPENAI_API_KEY=file-api-key\n"
                    "AZURE_OPENAI_ENDPOINT=https://file.openai.azure.com/\n"
                ))):
                    mock_exists.return_value = True
                    
                    with patch('src.core.extraction.extractor.AzureOpenAI') as MockClient:
                        client = get_openai_client()
                        
                        call_args = MockClient.call_args
                        assert call_args[1]['api_key'] == 'file-api-key'
    
    def test_get_client_tries_multiple_paths(self):
        """Test that function tries multiple property file locations"""
        with patch.dict(os.environ, {}, clear=True):
            with patch('os.path.exists') as mock_exists:
                # First two paths don't exist, third one does
                mock_exists.side_effect = [False, False, True, False]
                
                with patch('builtins.open', mock_open(read_data=(
                    "AZURE_OPENAI_API_KEY=test-key\n"
                    "AZURE_OPENAI_ENDPOINT=https://test.openai.azure.com/\n"
                ))):
                    with patch('src.core.extraction.extractor.AzureOpenAI'):
                        client = get_openai_client()
                        
                        # Should have checked multiple paths
                        assert mock_exists.call_count >= 3
    
    def test_get_client_missing_credentials_raises_error(self):
        """Test that missing credentials raises ValueError"""
        with patch.dict(os.environ, {}, clear=True):
            with patch('os.path.exists', return_value=False):
                with pytest.raises(ValueError) as exc_info:
                    get_openai_client()
                
                assert 'AZURE_OPENAI_API_KEY' in str(exc_info.value)
                assert 'AZURE_OPENAI_ENDPOINT' in str(exc_info.value)
    
    def test_get_client_partial_credentials_raises_error(self):
        """Test that only having API key raises ValueError"""
        with patch.dict(os.environ, {'AZURE_OPENAI_API_KEY': 'test-key'}):
            with patch('os.path.exists', return_value=False):
                with pytest.raises(ValueError):
                    get_openai_client()
    
    def test_get_client_ignores_comments_in_properties(self):
        """Test that comments in properties file are ignored"""
        with patch.dict(os.environ, {}, clear=True):
            with patch('os.path.exists', return_value=True):
                with patch('builtins.open', mock_open(read_data=(
                    "# This is a comment\n"
                    "  # Another comment\n"
                    "AZURE_OPENAI_API_KEY=test-key\n"
                    "# More comments\n"
                    "AZURE_OPENAI_ENDPOINT=https://test.openai.azure.com/\n"
                ))):
                    with patch('src.core.extraction.extractor.AzureOpenAI') as MockClient:
                        client = get_openai_client()
                        
                        call_args = MockClient.call_args
                        assert call_args[1]['api_key'] == 'test-key'
    
    def test_get_client_custom_api_version(self):
        """Test extracting custom API version from endpoint"""
        endpoint = 'https://test.openai.azure.com/?api-version=2024-06-01&other=param'
        
        with patch.dict(os.environ, {
            'AZURE_OPENAI_API_KEY': 'test-key',
            'AZURE_OPENAI_ENDPOINT': endpoint
        }):
            with patch('src.core.extraction.extractor.AzureOpenAI') as MockClient:
                client = get_openai_client()
                
                call_args = MockClient.call_args
                assert call_args[1]['api_version'] == '2024-06-01'
    
    def test_get_client_strips_whitespace_from_properties(self):
        """Test that whitespace is stripped from property values"""
        with patch.dict(os.environ, {}, clear=True):
            with patch('os.path.exists', return_value=True):
                with patch('builtins.open', mock_open(read_data=(
                    "AZURE_OPENAI_API_KEY=  test-key-with-spaces  \n"
                    "AZURE_OPENAI_ENDPOINT=  https://test.openai.azure.com/  \n"
                ))):
                    with patch('src.core.extraction.extractor.AzureOpenAI') as MockClient:
                        client = get_openai_client()
                        
                        call_args = MockClient.call_args
                        assert call_args[1]['api_key'] == 'test-key-with-spaces'
                        assert call_args[1]['azure_endpoint'].strip() == 'https://test.openai.azure.com/'


# ============================================================================
# Test Class: extract_structured_data - Success Cases
# ============================================================================

class TestExtractStructuredDataSuccess:
    """Test successful extraction scenarios"""
    
    def test_extract_with_valid_json_response(self, sample_html, valid_extracted_data, mock_config):
        """Test extraction with valid JSON response"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    assert result is not None
                    assert 'Brand' in result
                    assert 'Category' in result
                    assert 'Partnumber' in result
                    assert result['Brand']['brand_name_original'] == 'MISUMI'
    
    def test_extract_with_markdown_json(self, sample_html, valid_extracted_data, mock_config):
        """Test extraction when response is wrapped in markdown code block"""
        markdown_response = f"```json\n{json.dumps(valid_extracted_data)}\n```"
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(markdown_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    assert result is not None
                    assert result['Brand']['brand_name_original'] == 'MISUMI'
    
    def test_extract_with_code_block_no_json_label(self, sample_html, valid_extracted_data, mock_config):
        """Test extraction with code block but no 'json' label"""
        markdown_response = f"```\n{json.dumps(valid_extracted_data)}\n```"
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(markdown_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    assert result is not None
    
    def test_extract_with_category_name_override(self, sample_html, valid_extracted_data, mock_config):
        """Test that category_name parameter overrides LLM extraction"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(
                        sample_html, 
                        category_name='Override Category'
                    )
                    
                    assert result['Category']['category_name_original'] == 'Override Category'
    
    def test_extract_adds_missing_sections(self, sample_html, mock_config):
        """Test that missing sections are auto-added"""
        incomplete_data = {
            'Brand': {'brand_name_original': 'MISUMI'}
            # Missing Category, Partnumber, Image, Spec
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(incomplete_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):  # Suppress print statements
                        result = extract_structured_data(sample_html)
                        
                        assert 'Category' in result
                        assert 'Partnumber' in result
                        assert 'Image' in result
                        assert 'Spec' in result
    
    def test_extract_adds_default_spec_type(self, sample_html, mock_config):
        """Test that spec_type is added to specs missing it"""
        data_with_incomplete_specs = {
            'Brand': {'brand_name_original': 'MISUMI'},
            'Category': {},
            'Partnumber': {},
            'Image': {},
            'Spec': [
                {'spec_name': 'Material', 'spec_value': 'Steel'},  # Missing spec_type
                {'spec_name': 'Size', 'spec_value': '10mm', 'spec_type': 'Variable'}
            ]
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(data_with_incomplete_specs))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    assert result['Spec'][0]['spec_type'] == 'Fixed'
                    assert result['Spec'][1]['spec_type'] == 'Variable'
    
    def test_extract_with_image_extraction_config(self, sample_html, valid_extracted_data):
        """Test that image extraction config is logged"""
        config_with_images = {
            'system_prompt': 'Extract data',
            'extraction_prompt': 'Extract',
            'output_schema': {},
            'extract_images': True,
            'combine_spec_columns': False
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=config_with_images):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print') as mock_print:
                        result = extract_structured_data(sample_html, website='misumi')
                        
                        # Check that image extraction was logged
                        print_calls = [str(call) for call in mock_print.call_args_list]
                        assert any('extracting images' in str(call).lower() for call in print_calls)


# ============================================================================
# Test Class: extract_structured_data - Error Handling
# ============================================================================

class TestExtractStructuredDataErrors:
    """Test error handling scenarios"""
    
    def test_extract_with_json_parse_error_regex_recovery(self, sample_html, valid_extracted_data, mock_config):
        """Test JSON recovery using regex strategy"""
        # Invalid JSON with extra text
        invalid_response = f"Here is the data: {json.dumps(valid_extracted_data)} (end of response)"
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(invalid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(sample_html)
                        
                        assert result is not None
                        assert 'Brand' in result
    
    def test_extract_with_truncated_json_recovery(self, sample_html, mock_config):
        """Test JSON recovery by truncating incomplete data"""
        # Truncated JSON (incomplete)
        truncated_json = '{"Brand": {"brand_name_original": "MISUMI"}, "Category": {"category_name_original": "Fast'
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(truncated_json)
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(sample_html)
                        
                        # Should recover partial data
                        assert result is not None
                        assert 'Brand' in result
    
    def test_extract_with_completely_invalid_json(self, sample_html, mock_config):
        """Test that completely invalid JSON returns None"""
        invalid_response = "This is not JSON at all! No curly braces here."
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(invalid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(sample_html)
                        
                        assert result is None
    
    def test_extract_with_api_exception(self, sample_html, mock_config):
        """Test handling of API exceptions"""
        mock_client = MockAzureOpenAI()
        mock_client.chat.completions.create.side_effect = Exception("API Error")
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(sample_html)
                        
                        assert result is None
    
    def test_extract_handles_empty_response(self, sample_html, mock_config):
        """Test handling of empty API response"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse("")
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(sample_html)
                        
                        assert result is None


# ============================================================================
# Test Class: extract_structured_data - Prompt Construction
# ============================================================================

class TestPromptConstruction:
    """Test prompt construction and API calls"""
    
    def test_prompt_includes_html_content(self, sample_html, valid_extracted_data, mock_config):
        """Test that HTML content is included in prompt"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    # Check that create was called
                    assert mock_client.chat.completions.create.called
                    call_kwargs = mock_client.chat.completions.create.call_args[1]
                    
                    # Check that HTML is in the user message
                    user_message = call_kwargs['messages'][1]['content']
                    assert sample_html in user_message
    
    def test_prompt_includes_schema(self, sample_html, valid_extracted_data, mock_config):
        """Test that output schema is included in prompt"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    call_kwargs = mock_client.chat.completions.create.call_args[1]
                    user_message = call_kwargs['messages'][1]['content']
                    
                    # Check schema is in prompt
                    assert 'Brand' in user_message
                    assert 'Category' in user_message
    
    def test_api_called_with_correct_parameters(self, sample_html, valid_extracted_data, mock_config):
        """Test that API is called with correct parameters"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(sample_html)
                    
                    call_kwargs = mock_client.chat.completions.create.call_args[1]
                    
                    assert call_kwargs['model'] == 'gpt-4o'
                    assert call_kwargs['temperature'] == 0
                    assert call_kwargs['max_tokens'] == 16384
                    assert len(call_kwargs['messages']) == 2
                    assert call_kwargs['messages'][0]['role'] == 'system'
                    assert call_kwargs['messages'][1]['role'] == 'user'
    
    def test_uses_custom_deployment_name(self, sample_html, valid_extracted_data, mock_config):
        """Test using custom deployment name from environment"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'custom-gpt-4'}):
                    result = extract_structured_data(sample_html)
                    
                    call_kwargs = mock_client.chat.completions.create.call_args[1]
                    assert call_kwargs['model'] == 'custom-gpt-4'


# ============================================================================
# Test Class: Integration Tests
# ============================================================================

class TestIntegrationScenarios:
    """Integration tests for complete workflows"""
    
    def test_complete_extraction_workflow(self, sample_html, mock_config):
        """Test complete extraction workflow from HTML to structured data"""
        complete_data = {
            'Brand': {
                'brand_name_original': 'MISUMI',
                'brand_name_common': 'MISUMI',
                'subsidiary_cd': 'MIS'
            },
            'Category': {
                'category_name_original': 'Original Category',
                'category_name_common': 'Fasteners',
                'partnumber_rules': 'Rule 1',
                'series_name': 'Series A'
            },
            'Partnumber': {
                'part_number': 'ABC-123-456',
                'part_number_type': 'configurable',
                'cad_url': 'https://example.com/cad',
                'subsidiary_cd': 'SUB',
                'partnumber_rules': 'Rule 2',
                'series_name': 'Series B'
            },
            'Image': {
                'image_alt': ['Image 1', 'Image 2'],
                'image_pass': ['/img1.jpg', '/img2.jpg']
            },
            'Spec': [
                {'spec_name': 'Material', 'spec_value': 'Steel', 'spec_type': 'Fixed'},
                {'spec_name': 'Size', 'spec_value': '10-50mm', 'spec_type': 'Variable'}
            ]
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(complete_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(
                        sample_html,
                        category_name='Override Category',
                        website='misumi'
                    )
                    
                    # Verify all sections present
                    assert all(key in result for key in ['Brand', 'Category', 'Partnumber', 'Image', 'Spec'])
                    
                    # Verify category override
                    assert result['Category']['category_name_original'] == 'Override Category'
                    
                    # Verify specs have types
                    for spec in result['Spec']:
                        assert 'spec_type' in spec
    
    def test_extraction_with_minimal_llm_response(self, sample_html, mock_config):
        """Test extraction when LLM returns minimal data"""
        minimal_data = {
            'Brand': {'brand_name_original': 'TestBrand'}
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(minimal_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(sample_html)
                        
                        # Should auto-fill missing sections
                        assert 'Category' in result
                        assert 'Partnumber' in result
                        assert 'Image' in result
                        assert 'Spec' in result
                        
                        # Original data should be preserved
                        assert result['Brand']['brand_name_original'] == 'TestBrand'


# ============================================================================
# Test Class: Edge Cases
# ============================================================================

class TestEdgeCases:
    """Test edge cases and boundary conditions"""
    
    def test_extract_with_empty_html(self, valid_extracted_data, mock_config):
        """Test extraction with empty HTML string"""
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data("")
                    
                    assert result is not None
    
    def test_extract_with_very_large_html(self, valid_extracted_data, mock_config):
        """Test extraction with very large HTML content"""
        large_html = "<html><body>" + ("x" * 100000) + "</body></html>"
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(large_html)
                    
                    assert result is not None
    
    def test_extract_with_special_characters_in_html(self, valid_extracted_data, mock_config):
        """Test extraction with special characters in HTML"""
        special_html = """
        <html>
            <body>
                <div>Product™ with © symbols & "quotes" and 'apostrophes'</div>
                <div>Unicode: café, naïve, 日本語</div>
            </body>
        </html>
        """
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    result = extract_structured_data(special_html)
                    
                    assert result is not None
    
    def test_category_name_creates_category_section_if_missing(self, sample_html, mock_config):
        """Test that category_name creates Category section if not in response"""
        data_without_category = {
            'Brand': {'brand_name_original': 'MISUMI'}
            # No Category section
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(data_without_category))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=mock_config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print'):
                        result = extract_structured_data(
                            sample_html,
                            category_name='New Category'
                        )
                        
                        assert 'Category' in result
                        assert result['Category']['category_name_original'] == 'New Category'


# ============================================================================
# Test Class: Config-Specific Behavior
# ============================================================================

class TestConfigSpecificBehavior:
    """Test behavior specific to different configurations"""
    
    def test_combine_spec_columns_logged(self, sample_html, valid_extracted_data):
        """Test that combine_spec_columns config is logged"""
        config = {
            'system_prompt': 'Extract',
            'extraction_prompt': 'Extract data',
            'output_schema': {},
            'extract_images': False,
            'combine_spec_columns': True
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch('src.core.extraction.extractor.load_llm_config', return_value=config):
                with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                    with patch('builtins.print') as mock_print:
                        result = extract_structured_data(sample_html, website='nsk')
                        
                        print_calls = [str(call) for call in mock_print.call_args_list]
                        assert any('combining spec columns' in str(call).lower() for call in print_calls)
    
    def test_different_websites_use_different_configs(self, sample_html, valid_extracted_data):
        """Test that different websites load different configs"""
        misumi_config = {
            'system_prompt': 'MISUMI extractor',
            'extraction_prompt': 'Extract MISUMI data',
            'output_schema': {}
        }
        
        nsk_config = {
            'system_prompt': 'NSK extractor',
            'extraction_prompt': 'Extract NSK data',
            'output_schema': {}
        }
        
        mock_client = MockAzureOpenAI()
        mock_response = MockResponse(json.dumps(valid_extracted_data))
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.core.extraction.extractor.get_openai_client', return_value=mock_client):
            with patch.dict(os.environ, {'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o'}):
                # Test MISUMI
                with patch('src.core.extraction.extractor.load_llm_config', return_value=misumi_config) as mock_load:
                    result = extract_structured_data(sample_html, website='misumi')
                    mock_load.assert_called_with('misumi')
                
                # Test NSK
                with patch('src.core.extraction.extractor.load_llm_config', return_value=nsk_config) as mock_load:
                    result = extract_structured_data(sample_html, website='nsk')
                    mock_load.assert_called_with('nsk')


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])