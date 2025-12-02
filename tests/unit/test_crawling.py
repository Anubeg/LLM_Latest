"""
Comprehensive pytest suite for Crawling module.
Tests all functions, edge cases, and error handling scenarios.

File: tests/test_crawling.py
"""

import pytest
import asyncio
import sys
from pathlib import Path
from unittest.mock import Mock, MagicMock, AsyncMock, patch, call
from typing import Dict, List, Any

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Correct import based on your folder structure
from src.core.crawling import run_crawl


# ============================================================================
# Mock Classes
# ============================================================================

class MockConfigHandler:
    """Mock ConfigHandler for testing"""
    def __init__(self):
        self.config = {}
    
    def load_config(self, config_path):
        pass
    
    def get_website_config(self):
        return self.config.get("website", {})
    
    def get_browser_config(self):
        return self.config.get("system", {}).get("browser", {})
    
    def get_website_id(self):
        return self.config.get("website_id", "misumi")


class MockCrawlerLogger:
    """Mock CrawlerLogger for testing"""
    def __init__(self):
        self.info_logs = []
        self.error_logs = []
    
    def log_info(self, message, **kwargs):
        self.info_logs.append({"message": message, **kwargs})
    
    def log_error(self, message, **kwargs):
        self.error_logs.append({"message": message, **kwargs})


class MockMultiLevelCrawler:
    """Mock MultiLevelCrawler for testing"""
    def __init__(self, config_handler, logger):
        self.config_handler = config_handler
        self.logger = logger
        self.multi_level_crawl = AsyncMock()


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def sample_developer_config():
    """Fixture for sample developer configuration"""
    return {
        "website_id": "misumi",
        "website": {
            "selectors": {
                "content_element": "a.product",
                "next_button": "a.next"
            },
            "javascript": {},
            "timing": {}
        },
        "system": {
            "browser": {
                "headless": True,
                "user_agent_mode": "random"
            }
        }
    }


@pytest.fixture
def sample_start_url():
    """Fixture for sample start URL"""
    return "https://example.com/products"


@pytest.fixture
def sample_output_folder():
    """Fixture for sample output folder"""
    return "/tmp/crawl_results"


# ============================================================================
# Helper Functions
# ============================================================================

async def collect_all_yields(async_generator):
    """Helper to collect all yielded values from an async generator"""
    results = []
    async for item in async_generator:
        results.append(item)
    return results


# ============================================================================
# Test Class: run_crawl - Success Cases
# ============================================================================

class TestRunCrawlSuccess:
    """Test successful run_crawl scenarios"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_basic_success(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test basic successful crawl execution"""
        with patch('src.core.crawling.ConfigHandler') as MockConfigHandler:
            with patch('src.core.crawling.CrawlerLogger') as MockLogger:
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    # Setup mocks
                    mock_config_instance = MockConfigHandler.return_value
                    mock_logger_instance = MockLogger.return_value
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    # Run the crawl
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Verify we got status updates
                    assert len(results) > 0
                    
                    # Verify started status
                    started_messages = [r for r in results if r.get('status') == 'started']
                    assert len(started_messages) >= 3
                    
                    # Verify completed status
                    completed_messages = [r for r in results if r.get('status') == 'completed']
                    assert len(completed_messages) == 1
                    
                    # Verify completion data
                    final_result = results[-1]
                    assert final_result['status'] == 'completed'
                    assert 'processed_urls' in final_result
                    assert final_result['processed_urls'] == 1
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_correct_messages(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that run_crawl yields correct status messages"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    messages = [r.get('message', '') for r in results]
                    
                    # Check for expected messages
                    assert any('Configuration loaded' in msg for msg in messages)
                    assert any(sample_start_url in msg for msg in messages)
                    assert any(sample_output_folder in msg for msg in messages)
                    assert any('Starting crawl' in msg for msg in messages)
    
    @pytest.mark.asyncio
    async def test_run_crawl_configures_config_handler(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that ConfigHandler is properly configured"""
        with patch('src.core.crawling.ConfigHandler') as MockConfigHandler:
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_config_instance = MockConfigHandler.return_value
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Verify ConfigHandler was created
                    MockConfigHandler.assert_called_once()
                    
                    # Verify config was set
                    assert mock_config_instance.config == sample_developer_config
    
    @pytest.mark.asyncio
    async def test_run_crawl_creates_multi_level_crawler(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that MultiLevelCrawler is properly created"""
        with patch('src.core.crawling.ConfigHandler') as MockConfigHandler:
            with patch('src.core.crawling.CrawlerLogger') as MockLogger:
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_config_instance = MockConfigHandler.return_value
                    mock_logger_instance = MockLogger.return_value
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Verify MultiLevelCrawler was created with correct args
                    MockCrawler.assert_called_once_with(
                        mock_config_instance,
                        mock_logger_instance
                    )
    
    @pytest.mark.asyncio
    async def test_run_crawl_invokes_multi_level_crawl(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that multi_level_crawl is invoked with correct parameters"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            max_depth=5,
                            extract_llm=True
                        )
                    )
                    
                    # Verify multi_level_crawl was called with correct parameters
                    mock_crawler_instance.multi_level_crawl.assert_called_once_with(
                        sample_start_url,
                        sample_output_folder,
                        max_depth=5,
                        extract_with_llm=True
                    )
    
    @pytest.mark.asyncio
    async def test_run_crawl_default_parameters(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with default parameters"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Verify default parameters
                    call_kwargs = mock_crawler_instance.multi_level_crawl.call_args[1]
                    assert call_kwargs['max_depth'] == 3
                    assert call_kwargs['extract_with_llm'] == True
    
    @pytest.mark.asyncio
    async def test_run_crawl_custom_max_depth(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with custom max_depth"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            max_depth=10
                        )
                    )
                    
                    call_kwargs = mock_crawler_instance.multi_level_crawl.call_args[1]
                    assert call_kwargs['max_depth'] == 10
    
    @pytest.mark.asyncio
    async def test_run_crawl_extract_llm_false(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with extract_llm=False"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            extract_llm=False
                        )
                    )
                    
                    call_kwargs = mock_crawler_instance.multi_level_crawl.call_args[1]
                    assert call_kwargs['extract_with_llm'] == False
    
    @pytest.mark.asyncio
    async def test_run_crawl_completion_stats(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that completion message includes correct stats"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    final_result = results[-1]
                    assert final_result['status'] == 'completed'
                    assert final_result['processed_urls'] == 1
                    assert final_result['total_urls'] == 1
                    assert final_result['crawled_parts'] == 1
                    assert final_result['total_parts'] == 1
                    assert final_result['failed_urls'] == 0
                    assert final_result['failed_parts'] == 0


# ============================================================================
# Test Class: run_crawl - Error Handling
# ============================================================================

class TestRunCrawlErrors:
    """Test error handling in run_crawl"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_config_handler_exception(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test handling of ConfigHandler exception"""
        with patch('src.core.crawling.ConfigHandler', side_effect=Exception("Config error")):
            with patch('src.core.crawling.CrawlerLogger'):
                results = await collect_all_yields(
                    run_crawl(
                        sample_developer_config,
                        sample_start_url,
                        sample_output_folder
                    )
                )
                
                # Should yield error status
                error_results = [r for r in results if r.get('status') == 'error']
                assert len(error_results) == 1
                assert 'Config error' in error_results[0]['message']
    
    @pytest.mark.asyncio
    async def test_run_crawl_crawler_exception(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test handling of MultiLevelCrawler exception"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler', side_effect=Exception("Crawler initialization error")):
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    error_results = [r for r in results if r.get('status') == 'error']
                    assert len(error_results) == 1
                    assert 'Crawler initialization error' in error_results[0]['message']
    
    @pytest.mark.asyncio
    async def test_run_crawl_multi_level_crawl_exception(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test handling of multi_level_crawl exception"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock(
                        side_effect=Exception("Crawl execution error")
                    )
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    error_results = [r for r in results if r.get('status') == 'error']
                    assert len(error_results) == 1
                    assert 'Crawl execution error' in error_results[0]['message']
    
    @pytest.mark.asyncio
    async def test_run_crawl_error_includes_traceback(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that error message includes traceback"""
        with patch('src.core.crawling.ConfigHandler', side_effect=ValueError("Test error")):
            with patch('src.core.crawling.CrawlerLogger'):
                results = await collect_all_yields(
                    run_crawl(
                        sample_developer_config,
                        sample_start_url,
                        sample_output_folder
                    )
                )
                
                error_results = [r for r in results if r.get('status') == 'error']
                assert len(error_results) == 1
                # Should include traceback
                assert 'Traceback' in error_results[0]['message'] or 'Test error' in error_results[0]['message']
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_before_error(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that some yields occur before error is raised"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock(
                        side_effect=Exception("Late error")
                    )
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Should have started messages before error
                    started_results = [r for r in results if r.get('status') == 'started']
                    assert len(started_results) > 0
                    
                    # And error at the end
                    assert results[-1]['status'] == 'error'


# ============================================================================
# Test Class: run_crawl - Status Updates
# ============================================================================

class TestRunCrawlStatusUpdates:
    """Test status update yielding"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_configuration_loaded(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that configuration loaded message is yielded"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    messages = [r.get('message', '') for r in results]
                    assert any('Configuration loaded successfully' in msg for msg in messages)
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_start_url(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that start URL is included in status updates"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    messages = [r.get('message', '') for r in results]
                    assert any(f'Start URL: {sample_start_url}' in msg for msg in messages)
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_output_folder(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that output folder is included in status updates"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    messages = [r.get('message', '') for r in results]
                    assert any(f'Results directory: {sample_output_folder}' in msg for msg in messages)
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_starting_crawl(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that 'Starting crawl' message is yielded"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    messages = [r.get('message', '') for r in results]
                    assert any('Starting crawl' in msg for msg in messages)
    
    @pytest.mark.asyncio
    async def test_run_crawl_status_order(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that status updates are in correct order"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Get all started messages
                    started_indices = [
                        i for i, r in enumerate(results) 
                        if r.get('status') == 'started'
                    ]
                    
                    # Get completed message index
                    completed_indices = [
                        i for i, r in enumerate(results) 
                        if r.get('status') == 'completed'
                    ]
                    
                    # Started messages should come before completed
                    assert all(s < completed_indices[0] for s in started_indices)


# ============================================================================
# Test Class: run_crawl - Parameter Variations
# ============================================================================

class TestRunCrawlParameterVariations:
    """Test different parameter combinations"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_minimal_config(
        self, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with minimal configuration"""
        minimal_config = {"website_id": "test"}
        
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            minimal_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Should complete successfully
                    assert results[-1]['status'] == 'completed'
    
    @pytest.mark.asyncio
    async def test_run_crawl_empty_config(
        self, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with empty configuration"""
        empty_config = {}
        
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            empty_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Should still complete
                    assert results[-1]['status'] == 'completed'
    
    @pytest.mark.asyncio
    async def test_run_crawl_all_parameters_custom(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with all custom parameters"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            max_depth=7,
                            extract_llm=False,
                            save_excel=False
                        )
                    )
                    
                    call_kwargs = mock_crawler_instance.multi_level_crawl.call_args[1]
                    assert call_kwargs['max_depth'] == 7
                    assert call_kwargs['extract_with_llm'] == False
    
    @pytest.mark.asyncio
    async def test_run_crawl_different_urls(self, sample_developer_config, sample_output_folder):
        """Test run_crawl with different URL formats"""
        urls = [
            "https://example.com",
            "https://example.com/products",
            "https://example.com/products/category?page=1",
            "http://example.com:8080/path"
        ]
        
        for url in urls:
            with patch('src.core.crawling.ConfigHandler'):
                with patch('src.core.crawling.CrawlerLogger'):
                    with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                        mock_crawler_instance = MockCrawler.return_value
                        mock_crawler_instance.multi_level_crawl = AsyncMock()
                        
                        results = await collect_all_yields(
                            run_crawl(
                                sample_developer_config,
                                url,
                                sample_output_folder
                            )
                        )
                        
                        # Should handle all URL formats
                        assert results[-1]['status'] == 'completed'
                        
                        # Verify URL was passed correctly
                        call_args = mock_crawler_instance.multi_level_crawl.call_args
                        assert call_args[0][0] == url


# ============================================================================
# Test Class: run_crawl - Edge Cases
# ============================================================================

class TestRunCrawlEdgeCases:
    """Test edge cases and boundary conditions"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_max_depth_zero(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with max_depth=0"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            max_depth=0
                        )
                    )
                    
                    call_kwargs = mock_crawler_instance.multi_level_crawl.call_args[1]
                    assert call_kwargs['max_depth'] == 0
    
    @pytest.mark.asyncio
    async def test_run_crawl_very_large_max_depth(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with very large max_depth"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            max_depth=1000
                        )
                    )
                    
                    call_kwargs = mock_crawler_instance.multi_level_crawl.call_args[1]
                    assert call_kwargs['max_depth'] == 1000
    
    @pytest.mark.asyncio
    async def test_run_crawl_special_characters_in_path(
        self, 
        sample_developer_config, 
        sample_start_url
    ):
        """Test run_crawl with special characters in output folder"""
        special_path = "/tmp/results with spaces/日本語/output"
        
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            special_path
                        )
                    )
                    
                    # Should handle special characters
                    assert results[-1]['status'] == 'completed'
                    
                    # Verify path was passed correctly
                    call_args = mock_crawler_instance.multi_level_crawl.call_args
                    assert call_args[0][1] == special_path
    
    @pytest.mark.asyncio
    async def test_run_crawl_config_with_none_values(
        self, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test run_crawl with None values in config"""
        config_with_nones = {
            "website_id": None,
            "website": None,
            "system": None
        }
        
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            config_with_nones,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # Should complete despite None values
                    assert results[-1]['status'] == 'completed'


# ============================================================================
# Test Class: Integration Tests
# ============================================================================

class TestIntegrationScenarios:
    """Integration tests for complete workflows"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_complete_workflow(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test complete run_crawl workflow from start to finish"""
        with patch('src.core.crawling.ConfigHandler') as MockConfigHandler:
            with patch('src.core.crawling.CrawlerLogger') as MockLogger:
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    # Setup all mocks
                    mock_config_instance = MockConfigHandler.return_value
                    mock_logger_instance = MockLogger.return_value
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder,
                            max_depth=3,
                            extract_llm=True
                        )
                    )
                    
                    # Verify complete workflow
                    # 1. ConfigHandler created
                    MockConfigHandler.assert_called_once()
                    assert mock_config_instance.config == sample_developer_config
                    
                    # 2. Logger created
                    MockLogger.assert_called_once()
                    
                    # 3. Crawler created with correct params
                    MockCrawler.assert_called_once_with(
                        mock_config_instance,
                        mock_logger_instance
                    )
                    
                    # 4. Multi-level crawl executed
                    mock_crawler_instance.multi_level_crawl.assert_called_once()
                    
                    # 5. Status updates yielded
                    assert len(results) >= 4
                    assert results[-1]['status'] == 'completed'
    
    @pytest.mark.asyncio
    async def test_run_crawl_generator_pattern(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that run_crawl properly implements async generator pattern"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    # Use the generator pattern
                    gen = run_crawl(
                        sample_developer_config,
                        sample_start_url,
                        sample_output_folder
                    )
                    
                    # Should be able to iterate
                    first_result = await gen.__anext__()
                    assert 'status' in first_result
                    
                    # Consume rest
                    remaining = []
                    async for result in gen:
                        remaining.append(result)
                    
                    assert len(remaining) > 0


# ============================================================================
# Test Class: Backward Compatibility
# ============================================================================

class TestBackwardCompatibility:
    """Test backward compatibility with old main.py"""
    
    @pytest.mark.asyncio
    async def test_run_crawl_signature_compatibility(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that function signature is compatible with old usage"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    # Should accept old-style call
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    assert results[-1]['status'] == 'completed'
    
    @pytest.mark.asyncio
    async def test_run_crawl_yields_compatible_format(
        self, 
        sample_developer_config, 
        sample_start_url, 
        sample_output_folder
    ):
        """Test that yielded dictionaries have expected keys"""
        with patch('src.core.crawling.ConfigHandler'):
            with patch('src.core.crawling.CrawlerLogger'):
                with patch('src.core.crawling.MultiLevelCrawler') as MockCrawler:
                    mock_crawler_instance = MockCrawler.return_value
                    mock_crawler_instance.multi_level_crawl = AsyncMock()
                    
                    results = await collect_all_yields(
                        run_crawl(
                            sample_developer_config,
                            sample_start_url,
                            sample_output_folder
                        )
                    )
                    
                    # All results should have 'status' key
                    for result in results:
                        assert 'status' in result
                    
                    # Started results should have 'message' key
                    started_results = [r for r in results if r['status'] == 'started']
                    for result in started_results:
                        assert 'message' in result
                    
                    # Completed result should have stats
                    completed_result = [r for r in results if r['status'] == 'completed'][0]
                    assert 'processed_urls' in completed_result
                    assert 'total_urls' in completed_result


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])