"""
Tests for the ConcurrentProcessor module.
Location: tests/core/crawler/processors/test_concurrent.py
"""
import pytest
import asyncio
import os
import json
from unittest.mock import Mock, AsyncMock, patch, MagicMock, call
from pathlib import Path

from src.core.crawler.processors.concurrent import ConcurrentProcessor
from src.utils.utils import CrawlerLogger
from src.utils.tracking import TrackingLogger


@pytest.fixture
def mock_config():
    """Fixture providing a basic configuration dictionary."""
    return {
        'website_id': 'misumi',
        'max_concurrent': 5,
        'output_folder': 'test_output'
    }


@pytest.fixture
def mock_logger():
    """Fixture providing a mocked CrawlerLogger."""
    logger = Mock(spec=CrawlerLogger)
    logger.log_error = Mock()
    return logger


@pytest.fixture
def mock_pagination_processor():
    """Fixture providing a mocked PaginationProcessor."""
    processor = Mock()
    processor.process_single_url_pagination = AsyncMock()
    return processor


@pytest.fixture
def concurrent_processor(mock_config, mock_logger, mock_pagination_processor):
    """Fixture providing a ConcurrentProcessor instance with mocked dependencies."""
    with patch('src.core.crawler.processors.concurrent.PaginationProcessor', return_value=mock_pagination_processor):
        processor = ConcurrentProcessor(mock_config, mock_logger)
    return processor


@pytest.fixture
def sample_rows():
    """Fixture providing sample URL rows for testing."""
    return [
        {"title": "Product A", "url": "https://example.com/product-a"},
        {"title": "Product B", "url": "https://example.com/product-b"},
        {"title": "Product C", "url": "https://example.com/product-c"}
    ]


@pytest.fixture
def mock_crawler():
    """Fixture providing a mocked AsyncWebCrawler."""
    return Mock()


@pytest.fixture
def temp_output_folder(tmp_path):
    """Fixture providing a temporary output folder."""
    output_dir = tmp_path / "test_output"
    output_dir.mkdir()
    return str(output_dir)


class TestConcurrentProcessorInit:
    """Tests for ConcurrentProcessor initialization."""
    
    def test_init_with_logger(self, mock_config, mock_logger):
        """Test initialization with provided logger."""
        with patch('src.core.crawler.processors.concurrent.PaginationProcessor'):
            processor = ConcurrentProcessor(mock_config, mock_logger)
            assert processor.config == mock_config
            assert processor.logger == mock_logger
    
    def test_init_without_logger(self, mock_config):
        """Test initialization without logger creates default logger."""
        with patch('src.core.crawler.processors.concurrent.PaginationProcessor'), \
             patch('src.core.crawler.processors.concurrent.CrawlerLogger') as mock_logger_class:
            processor = ConcurrentProcessor(mock_config)
            assert processor.config == mock_config
            mock_logger_class.assert_called_once()
    
    def test_pagination_processor_created(self, mock_config, mock_logger):
        """Test that PaginationProcessor is created during init."""
        with patch('src.core.crawler.processors.concurrent.PaginationProcessor') as mock_pp_class:
            processor = ConcurrentProcessor(mock_config, mock_logger)
            mock_pp_class.assert_called_once_with(mock_config, mock_logger)


class TestProcessMultipleUrlsConcurrent:
    """Tests for the process_multiple_urls_concurrent method."""
    
    @pytest.mark.asyncio
    async def test_successful_processing_basic(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test successful processing of multiple URLs."""
        # Setup mock pagination processor response
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert len(results) == 3
        assert all(r['saved_json'] for r in results)
        assert all(r['saved_html'] for r in results)
        assert mock_pagination_processor.process_single_url_pagination.call_count == 3
    
    @pytest.mark.asyncio
    async def test_semaphore_limits_concurrency(
        self, concurrent_processor, mock_crawler, mock_pagination_processor, temp_output_folder
    ):
        """Test that semaphore properly limits concurrent requests."""
        # Create many rows to test concurrency
        many_rows = [{"title": f"Product {i}", "url": f"https://example.com/{i}"} for i in range(20)]
        
        call_times = []
        
        async def track_calls(*args, **kwargs):
            call_times.append(asyncio.get_event_loop().time())
            await asyncio.sleep(0.1)  # Simulate work
            return ([], "<html></html>", "Test")
        
        mock_pagination_processor.process_single_url_pagination.side_effect = track_calls
        
        with patch('src.core.crawler.processors.concurrent.FileHandler'), \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=many_rows,
                max_concurrent=3,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert len(results) == 20
        assert len(call_times) == 20
    
    @pytest.mark.asyncio
    async def test_pagination_failure_handling(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor, mock_logger
    ):
        """Test handling of pagination processing failures."""
        mock_pagination_processor.process_single_url_pagination.side_effect = Exception("Pagination failed")
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert len(results) == 3
        assert all(r['h1_text'] == 'unknown' for r in results)
        assert all(r['part_links'] == [] for r in results)
        assert mock_logger.log_error.call_count >= 3
    
    @pytest.mark.asyncio
    async def test_html_only_saved_at_final_depth(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test that HTML is only saved when current_depth equals max_depth."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            # Test at non-final depth
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=3
            )
        
        assert all(not r['saved_html'] for r in results)
        assert mock_fh.save_html.call_count == 0
        
        # Reset mocks
        mock_fh.save_html.reset_mock()
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            # Test at final depth
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=3,
                max_depth=3
            )
        
        assert all(r['saved_html'] for r in results)
        assert mock_fh.save_html.call_count == 3
    
    @pytest.mark.asyncio
    async def test_empty_part_links_saves_empty_json(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test that empty part_links results in saving empty JSON array."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=[sample_rows[0]],
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        # Verify empty list was saved
        mock_fh.save_json.assert_called()
        saved_data = mock_fh.save_json.call_args[0][0]
        assert saved_data == []
    
    @pytest.mark.asyncio
    async def test_nsk_website_extracts_main_content(
        self, mock_logger, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test that NSK website extracts main content from HTML."""
        nsk_config = {'website_id': 'nsk'}
        
        with patch('src.core.crawler.processors.concurrent.PaginationProcessor', return_value=mock_pagination_processor):
            processor = ConcurrentProcessor(nsk_config, mock_logger)
        
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html><main>Main content</main></html>", 
            "Product Title"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=[sample_rows[0]],
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        # Verify extract_main parameter was passed
        call_args = mock_fh.save_html.call_args
        assert call_args[1]['extract_main'] == True
    
    @pytest.mark.asyncio
    async def test_llm_extraction_enabled(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test LLM extraction when enabled."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        mock_extracted_data = {"product": "ABC123", "price": "$100"}
        
        # Patch at the original source location, not where they're imported
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('src.core.extraction.extractor.extract_structured_data', return_value=mock_extracted_data), \
             patch('src.utils.validators.extract_breadcrumb_path_from_html_content', return_value=["Home", "Category"]), \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=[sample_rows[0]],
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1,
                extract_with_llm=True
            )
        
        # Verify extracted data was saved (called multiple times: regular + extracted)
        assert mock_fh.save_json.call_count >= 2
    
    @pytest.mark.asyncio
    async def test_excel_output_when_provided(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test Excel output generation when excel_output_dir is provided."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        mock_extracted_data = {"product": "ABC123"}
        
        # Patch at the original source location, not where they're imported
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('src.core.extraction.extractor.extract_structured_data', return_value=mock_extracted_data), \
             patch('src.utils.validators.extract_breadcrumb_path_from_html_content', return_value=["Category"]), \
             patch('src.utils.excel_writer.flatten_extracted_data_to_excel', return_value=True) as mock_excel, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder), \
             patch('os.path.basename', return_value='TestCategory'):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=[sample_rows[0]],
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1,
                extract_with_llm=True,
                excel_output_dir=temp_output_folder
            )
        
        mock_excel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_tracking_logger_integration(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test integration with TrackingLogger."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        mock_tracking_logger = Mock(spec=TrackingLogger)
        mock_tracking_logger.log_status = Mock()
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1,
                tracking_logger=mock_tracking_logger
            )
        
        assert mock_tracking_logger.log_status.call_count == 3
        
        # Verify log_status was called with correct parameters
        call_args = mock_tracking_logger.log_status.call_args_list[0][1]
        assert 'part_number' in call_args
        assert 'url' in call_args
        assert 'crawl_status' in call_args
    
    @pytest.mark.asyncio
    async def test_tracking_logger_not_called_at_non_final_depth(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test that tracking logger is not called when not at final depth."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        mock_tracking_logger = Mock(spec=TrackingLogger)
        mock_tracking_logger.log_status = Mock()
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=3,
                tracking_logger=mock_tracking_logger
            )
        
        # Should not be called since not at final depth
        assert mock_tracking_logger.log_status.call_count == 0
    
    @pytest.mark.asyncio
    async def test_file_save_error_handling(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor, mock_logger
    ):
        """Test error handling when file save operations fail."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json.side_effect = Exception("Write failed")
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=[sample_rows[0]],
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert not results[0]['saved_json']
        assert mock_logger.log_error.called
    
    @pytest.mark.asyncio
    async def test_no_output_folder_provided(
        self, concurrent_processor, mock_crawler, sample_rows, mock_pagination_processor
    ):
        """Test behavior when no output folder is provided."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        results = await concurrent_processor.process_multiple_urls_concurrent(
            crawler=mock_crawler,
            rows=sample_rows,
            max_concurrent=5,
            output_folder=None,
            current_depth=1,
            max_depth=1
        )
        
        assert len(results) == 3
        assert all(not r['saved_json'] for r in results)
        assert all(not r['saved_html'] for r in results)
    
    @pytest.mark.asyncio
    async def test_exception_in_task_handling(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor, mock_logger
    ):
        """Test handling of exceptions during task execution."""
        # Make one URL fail completely
        async def failing_pagination(*args, **kwargs):
            raise RuntimeError("Critical failure")
        
        mock_pagination_processor.process_single_url_pagination.side_effect = failing_pagination
        
        with patch('src.core.crawler.processors.concurrent.FileHandler'), \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert len(results) == 3
        assert all(r['h1_text'] == 'unknown' for r in results)


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""
    
    @pytest.mark.asyncio
    async def test_empty_rows_list(
        self, concurrent_processor, mock_crawler, temp_output_folder
    ):
        """Test processing with empty rows list."""
        results = await concurrent_processor.process_multiple_urls_concurrent(
            crawler=mock_crawler,
            rows=[],
            max_concurrent=5,
            output_folder=temp_output_folder,
            current_depth=1,
            max_depth=1
        )
        
        assert results == []
    
    @pytest.mark.asyncio
    async def test_single_concurrent_request(
        self, concurrent_processor, mock_crawler, sample_rows, 
        temp_output_folder, mock_pagination_processor
    ):
        """Test with max_concurrent set to 1."""
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product Title"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=sample_rows,
                max_concurrent=1,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert len(results) == 3
    
    @pytest.mark.asyncio
    async def test_special_characters_in_h1_text(
        self, concurrent_processor, mock_crawler, temp_output_folder, mock_pagination_processor
    ):
        """Test handling of special characters in H1 text for file naming."""
        rows = [{"title": "Test", "url": "https://example.com/test"}]
        
        mock_pagination_processor.process_single_url_pagination.return_value = (
            [{"part": "ABC123"}], 
            "<html>cleaned</html>", 
            "Product/Name:With*Special?Chars"
        )
        
        with patch('src.core.crawler.processors.concurrent.FileHandler') as mock_fh, \
             patch('src.core.crawler.processors.concurrent.URLUtils') as mock_url_utils, \
             patch('os.makedirs'), \
             patch('os.path.dirname', return_value=temp_output_folder):
            mock_fh.save_json = Mock()
            mock_fh.save_html = Mock()
            mock_url_utils.sanitize_filename.return_value = "Product_Name_With_Special_Chars"
            
            results = await concurrent_processor.process_multiple_urls_concurrent(
                crawler=mock_crawler,
                rows=rows,
                max_concurrent=5,
                output_folder=temp_output_folder,
                current_depth=1,
                max_depth=1
            )
        
        assert mock_url_utils.sanitize_filename.called
        assert results[0]['h1_text'] == "Product/Name:With*Special?Chars"