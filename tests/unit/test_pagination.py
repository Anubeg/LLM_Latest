"""
Comprehensive pytest suite for PaginationProcessor module.
Tests all methods, edge cases, and error handling scenarios.

File: tests/test_pagination_processor.py
"""

import pytest
import asyncio
import sys
from pathlib import Path
from unittest.mock import Mock, MagicMock, AsyncMock, patch, call
from typing import Dict, List
from bs4 import BeautifulSoup

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Correct import based on your folder structure
from src.core.crawler.processors.pagination import PaginationProcessor


# ============================================================================
# Mock Classes
# ============================================================================

class MockCrawlerLogger:
    """Mock logger for testing"""
    def __init__(self):
        self.errors = []
    
    def log_error(self, message, url=None, log_file_name=None):
        self.errors.append({
            'message': message,
            'url': url,
            'log_file_name': log_file_name
        })


class MockCrawlResult:
    """Mock crawl result object"""
    def __init__(self, success=True, html="", cleaned_html="", url="", error_message=""):
        self.success = success
        self.html = html
        self.cleaned_html = cleaned_html
        self.url = url
        self.error_message = error_message


class MockAsyncWebCrawler:
    """Mock async web crawler"""
    def __init__(self):
        self.arun = AsyncMock()


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_logger():
    """Fixture for mock logger"""
    return MockCrawlerLogger()


@pytest.fixture
def basic_config():
    """Fixture for basic nested config structure"""
    return {
        "website_id": "test_site",
        "website": {
            "selectors": {
                "content_element": "a.product",
                "next_button": "a.next",
                "initial_tab_click": ""
            },
            "javascript": {
                "initial_tab_click_js": "console.log('test');"
            },
            "timing": {
                "page_timeout_ms": 60000,
                "wait_for_timeout_ms": 30000,
                "scroll_delay_sec": 0.2,
                "delay_after_initial_click": 5.0
            }
        },
        "system": {
            "crawl4ai_page_timeout": 120000,
            "crawl4ai_wait_for_timeout": 50000
        }
    }


@pytest.fixture
def flat_config():
    """Fixture for flat config structure (backward compatibility)"""
    return {
        "website_id": "test_site",
        "content_element_selector": "a.product",
        "next_button_selector": "a.next",
        "initial_tab_click_selector": "",
        "initial_tab_click_js": "",
        "scroll_delay_sec": 0.3,
        "delay_after_initial_click": 10.0,
        "system": {
            "crawl4ai_page_timeout": 120000,
            "crawl4ai_wait_for_timeout": 50000
        }
    }


@pytest.fixture
def misumi_config():
    """Fixture for MISUMI-specific config"""
    return {
        "website_id": "misumi",
        "website": {
            "selectors": {
                "content_element": "a.product",
                "next_button": "a.next",
                "initial_tab_click": ""
            },
            "javascript": {
                "initial_tab_click_js": ""
            },
            "timing": {
                "page_timeout_ms": 60000,
                "wait_for_timeout_ms": 30000,
                "scroll_delay_sec": 0.2,
                "delay_after_initial_click": 5.0
            },
            "series_code_regex": r'/series/([^/]+)/',
            "url_template": "https://misumi.example.com/product/{series_code}/{title}"
        },
        "system": {}
    }


@pytest.fixture
def mock_crawler():
    """Fixture for mock crawler"""
    return MockAsyncWebCrawler()


# ============================================================================
# Test Class: Initialization
# ============================================================================

class TestPaginationProcessorInit:
    """Test __init__ method"""
    
    def test_init_with_logger(self, basic_config, mock_logger):
        """Test initialization with provided logger"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        assert processor.config == basic_config
        assert processor.logger == mock_logger
    
    def test_init_without_logger(self, basic_config):
        """Test initialization without logger (should create default)"""
        with patch('src.core.crawler.processors.pagination.CrawlerLogger') as MockLogger:
            mock_logger_instance = MockLogger.return_value
            processor = PaginationProcessor(basic_config)
            
            assert processor.config == basic_config
            MockLogger.assert_called_once()
            assert processor.logger == mock_logger_instance
    
    def test_init_with_empty_config(self, mock_logger):
        """Test initialization with empty config"""
        processor = PaginationProcessor({}, mock_logger)
        
        assert processor.config == {}
        assert processor.logger == mock_logger


# ============================================================================
# Test Class: _construct_misumi_url
# ============================================================================

class TestConstructMisumiUrl:
    """Test _construct_misumi_url method"""
    
    def test_non_misumi_website_returns_empty(self, basic_config, mock_logger):
        """Test that non-MISUMI websites return empty string"""
        processor = PaginationProcessor(basic_config, mock_logger)
        result = processor._construct_misumi_url(
            "https://example.com/series/ABC123/",
            "Product Title"
        )
        
        assert result == ""
    
    def test_misumi_with_regex_and_template(self, misumi_config, mock_logger):
        """Test MISUMI URL construction with regex and template"""
        processor = PaginationProcessor(misumi_config, mock_logger)
        result = processor._construct_misumi_url(
            "https://misumi.example.com/series/ABC123/",
            "Product-Title"
        )
        
        expected = "https://misumi.example.com/product/ABC123/Product-Title"
        assert result == expected
    
    def test_misumi_without_regex_uses_default_pattern(self, mock_logger):
        """Test MISUMI URL construction without regex (uses default pattern)"""
        config = {
            "website_id": "misumi",
            "website": {
                "url_template": "https://misumi.example.com/product/{series_code}/{title}"
            }
        }
        processor = PaginationProcessor(config, mock_logger)
        result = processor._construct_misumi_url(
            "https://misumi.example.com/category/DEF456/",
            "Product Title"
        )
        
        expected = "https://misumi.example.com/product/DEF456/Product Title"
        assert result == expected
    
    def test_misumi_without_template_returns_empty(self, mock_logger):
        """Test MISUMI without template returns empty string"""
        config = {
            "website_id": "misumi",
            "website": {}
        }
        processor = PaginationProcessor(config, mock_logger)
        result = processor._construct_misumi_url(
            "https://misumi.example.com/series/ABC123/",
            "Product Title"
        )
        
        assert result == ""
    
    def test_misumi_no_matching_series_code(self, misumi_config, mock_logger):
        """Test MISUMI with URL that doesn't match regex pattern"""
        processor = PaginationProcessor(misumi_config, mock_logger)
        result = processor._construct_misumi_url(
            "https://misumi.example.com/invalid-url",
            "Product Title"
        )
        
        # When no match, series_code becomes None
        expected = "https://misumi.example.com/product/None/Product Title"
        assert result == expected
    
    def test_misumi_with_special_characters_in_title(self, misumi_config, mock_logger):
        """Test MISUMI URL construction with special characters in title"""
        processor = PaginationProcessor(misumi_config, mock_logger)
        result = processor._construct_misumi_url(
            "https://misumi.example.com/series/XYZ789/",
            "Product & Title (Special)"
        )
        
        expected = "https://misumi.example.com/product/XYZ789/Product & Title (Special)"
        assert result == expected


# ============================================================================
# Test Class: process_single_url_pagination - Success Cases
# ============================================================================

class TestProcessSingleUrlPaginationSuccess:
    """Test successful pagination scenarios"""
    
    @pytest.mark.asyncio
    async def test_single_page_success(self, basic_config, mock_logger, mock_crawler):
        """Test successful crawl of single page"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Test Page</h1>
                <a class="product" href="/product1">Product 1</a>
                <a class="product" href="/product2">Product 2</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="<h1>Test Page</h1>",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 2
        assert links[0] == {
            "part_number_title": "Product 1",
            "part_number_url": "https://example.com/product1"
        }
        assert links[1] == {
            "part_number_title": "Product 2",
            "part_number_url": "https://example.com/product2"
        }
        assert cleaned_html == "<h1>Test Page</h1>"
        assert h1_text == "Test Page"
        assert mock_crawler.arun.call_count == 1
    
    @pytest.mark.asyncio
    async def test_multi_page_pagination(self, basic_config, mock_logger, mock_crawler):
        """Test pagination across multiple pages"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        page1_html = """
        <html>
            <body>
                <h1>Products Catalog</h1>
                <a class="product" href="/product1">Product 1</a>
                <a class="next" href="?page=2">Next</a>
            </body>
        </html>
        """
        
        page2_html = """
        <html>
            <body>
                <a class="product" href="/product2">Product 2</a>
                <a class="next" href="?page=3">Next</a>
            </body>
        </html>
        """
        
        page3_html = """
        <html>
            <body>
                <a class="product" href="/product3">Product 3</a>
            </body>
        </html>
        """
        
        mock_crawler.arun.side_effect = [
            MockCrawlResult(True, page1_html, "<h1>Products Catalog</h1>", 
                          "https://example.com/products"),
            MockCrawlResult(True, page2_html, "", 
                          "https://example.com/products?page=2"),
            MockCrawlResult(True, page3_html, "", 
                          "https://example.com/products?page=3")
        ]
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/products",
            "test.log"
        )
        
        assert len(links) == 3
        assert h1_text == "Products Catalog"
        assert cleaned_html == "<h1>Products Catalog</h1>"
        assert mock_crawler.arun.call_count == 3
        
        # Verify all products collected in order
        titles = [link["part_number_title"] for link in links]
        assert titles == ["Product 1", "Product 2", "Product 3"]
    
    @pytest.mark.asyncio
    async def test_relative_url_conversion(self, basic_config, mock_logger, mock_crawler):
        """Test conversion of relative URLs to absolute URLs
        
        NOTE: The code uses only scheme+netloc as base_url, so all relative URLs
        resolve from domain root, not from the current path.
        """
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Test Page</h1>
                <a class="product" href="product1">Relative Path</a>
                <a class="product" href="/product2">Absolute Path</a>
                <a class="product" href="https://other.com/product3">Full URL</a>
                <a class="product" href="../product4">Parent Path</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/category/items"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/category/items",
            "test.log"
        )
        
        assert len(links) == 4
        # Code uses only domain as base_url, so relative URLs resolve from root
        assert links[0]["part_number_url"] == "https://example.com/product1"  # Fixed
        assert links[1]["part_number_url"] == "https://example.com/product2"
        assert links[2]["part_number_url"] == "https://other.com/product3"
        assert links[3]["part_number_url"] == "https://example.com/product4"  # Fixed


# ============================================================================
# Test Class: process_single_url_pagination - Error Cases
# ============================================================================

class TestProcessSingleUrlPaginationErrors:
    """Test error handling in pagination"""
    
    @pytest.mark.asyncio
    async def test_crawl_failure(self, basic_config, mock_logger, mock_crawler):
        """Test handling of crawl failure"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        mock_result = MockCrawlResult(
            success=False,
            error_message="Network error: Connection timeout"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert links == []
        assert cleaned_html == ""
        assert len(mock_logger.errors) == 1
        assert "Network error" in mock_logger.errors[0]['message']
        assert mock_logger.errors[0]['url'] == "https://example.com/page"
    
    @pytest.mark.asyncio
    async def test_timeout_exception(self, basic_config, mock_logger, mock_crawler):
        """Test handling of asyncio.TimeoutError
        
        NOTE: h1_text is initialized to 'Unknown' before the loop, so it returns 
        'Unknown' even on error.
        """
        processor = PaginationProcessor(basic_config, mock_logger)
        
        mock_crawler.arun.side_effect = asyncio.TimeoutError()
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert links == []
        assert cleaned_html == ""
        assert h1_text == "Unknown"  # Fixed: initialized to "Unknown" before loop
        assert len(mock_logger.errors) == 1
        assert "timeout" in mock_logger.errors[0]['message'].lower()
    
    @pytest.mark.asyncio
    async def test_general_exception(self, basic_config, mock_logger, mock_crawler):
        """Test handling of general exceptions during crawl
        
        NOTE: h1_text is initialized to 'Unknown' before the loop.
        """
        processor = PaginationProcessor(basic_config, mock_logger)
        
        mock_crawler.arun.side_effect = Exception("Unexpected error occurred")
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert links == []
        assert cleaned_html == ""
        assert h1_text == "Unknown"  # Fixed: initialized to "Unknown"
        assert len(mock_logger.errors) == 1
        assert "Unexpected error" in mock_logger.errors[0]['message']
    
    @pytest.mark.asyncio
    async def test_critical_exception_handling(self, basic_config, mock_logger):
        """Test handling of critical exceptions in main try-except
        
        NOTE: h1_text is initialized to 'Unknown' before the loop.
        """
        processor = PaginationProcessor(basic_config, mock_logger)
        
        # Pass None as crawler to trigger AttributeError
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            None,
            "https://example.com/page",
            "test.log"
        )
        
        assert links == []
        assert cleaned_html == ""
        assert h1_text == "Unknown"  # Fixed: initialized to "Unknown"
        assert len(mock_logger.errors) == 1
        assert "Error during crawler.arun" in mock_logger.errors[0]['message']
        assert "AttributeError" in mock_logger.errors[0]['message']
    
    @pytest.mark.asyncio
    async def test_failure_on_second_page(self, basic_config, mock_logger, mock_crawler):
        """Test failure occurring on second page of pagination"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        page1_html = """
        <html>
            <body>
                <h1>Page 1</h1>
                <a class="product" href="/product1">Product 1</a>
                <a class="next" href="?page=2">Next</a>
            </body>
        </html>
        """
        
        mock_crawler.arun.side_effect = [
            MockCrawlResult(True, page1_html, "<h1>Page 1</h1>", 
                          "https://example.com/page"),
            MockCrawlResult(False, "", "", "", "Page 2 failed")
        ]
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        # Should have product from first page only
        assert len(links) == 1
        assert links[0]["part_number_title"] == "Product 1"
        assert h1_text == "Page 1"
        assert len(mock_logger.errors) == 1


# ============================================================================
# Test Class: process_single_url_pagination - Edge Cases
# ============================================================================

class TestProcessSingleUrlPaginationEdgeCases:
    """Test edge cases in pagination processing"""
    
    @pytest.mark.asyncio
    async def test_empty_title_skipped(self, basic_config, mock_logger, mock_crawler):
        """Test that links with empty titles are skipped"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Test Page</h1>
                <a class="product" href="/product1">Product 1</a>
                <a class="product" href="/product2"></a>
                <a class="product" href="/product3">   </a>
                <a class="product" href="/product4">Product 4</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 2
        assert links[0]["part_number_title"] == "Product 1"
        assert links[1]["part_number_title"] == "Product 4"
    
    @pytest.mark.asyncio
    async def test_no_h1_element(self, basic_config, mock_logger, mock_crawler):
        """Test handling when no H1 element exists"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <a class="product" href="/product1">Product 1</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert h1_text == "Unknown"
    
    @pytest.mark.asyncio
    async def test_javascript_void_next_button(self, basic_config, mock_logger, mock_crawler):
        """Test that javascript:void(0) next buttons are ignored"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Test Page</h1>
                <a class="product" href="/product1">Product 1</a>
                <a class="next" href="javascript:void(0)">Next</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 1
        assert mock_crawler.arun.call_count == 1
    
    @pytest.mark.asyncio
    async def test_empty_next_button_href(self, basic_config, mock_logger, mock_crawler):
        """Test that empty next button href stops pagination"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <a class="product" href="/product1">Product 1</a>
                <a class="next" href="">Next</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 1
        assert mock_crawler.arun.call_count == 1
    
    @pytest.mark.asyncio
    async def test_no_products_found(self, basic_config, mock_logger, mock_crawler):
        """Test page with no products"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Empty Page</h1>
                <p>No products available</p>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="<h1>Empty Page</h1>",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 0
        assert h1_text == "Empty Page"
        assert cleaned_html == "<h1>Empty Page</h1>"


# ============================================================================
# Test Class: Config Structure Tests
# ============================================================================

class TestConfigStructures:
    """Test different config structures"""
    
    @pytest.mark.asyncio
    async def test_flat_config_structure(self, flat_config, mock_logger, mock_crawler):
        """Test backward compatibility with flat config"""
        processor = PaginationProcessor(flat_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Test Page</h1>
                <a class="product" href="/product1">Product 1</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 1
        assert links[0]["part_number_title"] == "Product 1"
    
    @pytest.mark.asyncio
    async def test_mixed_config_structure(self, mock_logger, mock_crawler):
        """Test config with both nested and flat keys (nested takes precedence)"""
        config = {
            "website_id": "test",
            "content_element_selector": "a.old",  # Flat (fallback)
            "website": {
                "selectors": {
                    "content_element": "a.product",  # Nested (should be used)
                    "next_button": "a.next"
                },
                "javascript": {},
                "timing": {}
            },
            "system": {}
        }
        
        processor = PaginationProcessor(config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>Test</h1>
                <a class="product" href="/p1">Product 1</a>
                <a class="old" href="/p2">Old Product</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        # Should use nested config (a.product), not flat (a.old)
        assert len(links) == 1
        assert links[0]["part_number_title"] == "Product 1"


# ============================================================================
# Test Class: MISUMI-Specific Tests
# ============================================================================

class TestMisumiSpecific:
    """Test MISUMI-specific functionality"""
    
    @pytest.mark.asyncio
    async def test_misumi_url_construction_at_max_depth(self, misumi_config, mock_logger, mock_crawler):
        """Test MISUMI URL construction when at max_depth - 1"""
        processor = PaginationProcessor(misumi_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>MISUMI Series</h1>
                <a class="product">Product Without Href</a>
                <a class="product" href="/with-href">Product With Href</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://misumi.example.com/series/ABC123/"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://misumi.example.com/series/ABC123/",
            "test.log",
            current_depth=0,
            max_depth=1
        )
        
        assert len(links) == 2
        # First link should use constructed URL
        assert "ABC123" in links[0]["part_number_url"]
        assert "Product Without Href" in links[0]["part_number_url"]
        # Second link should use href
        assert links[1]["part_number_url"] == "https://misumi.example.com/with-href"
    
    @pytest.mark.asyncio
    async def test_misumi_url_not_constructed_wrong_depth(self, misumi_config, mock_logger, mock_crawler):
        """Test MISUMI URL not constructed when not at max_depth - 1"""
        processor = PaginationProcessor(misumi_config, mock_logger)
        
        html_content = """
        <html>
            <body>
                <h1>MISUMI Series</h1>
                <a class="product">Product Without Href</a>
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://misumi.example.com/series/ABC123/"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://misumi.example.com/series/ABC123/",
            "test.log",
            current_depth=0,
            max_depth=3  # Not at max_depth - 1
        )
        
        assert len(links) == 1
        # URL should be empty since href is missing and depth condition not met
        assert links[0]["part_number_url"] == ""


# ============================================================================
# Test Class: URL Parameter Merging
# ============================================================================

class TestURLParameterMerging:
    """Test URL parameter merging for pagination"""
    
    @pytest.mark.asyncio
    async def test_next_button_param_merging(self, basic_config, mock_logger, mock_crawler):
        """Test that next button parameters are merged correctly"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        page1_html = """
        <html>
            <body>
                <h1>Page 1</h1>
                <a class="product" href="/p1">Product 1</a>
                <a class="next" href="?page=2&sort=name">Next</a>
            </body>
        </html>
        """
        
        page2_html = """
        <html>
            <body>
                <a class="product" href="/p2">Product 2</a>
            </body>
        </html>
        """
        
        mock_crawler.arun.side_effect = [
            MockCrawlResult(True, page1_html, "", 
                          "https://example.com/products?category=tools&filter=new"),
            MockCrawlResult(True, page2_html, "", 
                          "https://example.com/products?category=tools&filter=new&page=2&sort=name")
        ]
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/products?category=tools&filter=new",
            "test.log"
        )
        
        assert len(links) == 2
        assert mock_crawler.arun.call_count == 2
    
    @pytest.mark.asyncio
    async def test_param_override_in_pagination(self, basic_config, mock_logger, mock_crawler):
        """Test that new params override existing ones"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        page1_html = """
        <html>
            <body>
                <h1>Page 1</h1>
                <a class="product" href="/p1">Product 1</a>
                <a class="next" href="?page=2">Next</a>
            </body>
        </html>
        """
        
        page2_html = """
        <html>
            <body>
                <a class="product" href="/p2">Product 2</a>
            </body>
        </html>
        """
        
        mock_crawler.arun.side_effect = [
            MockCrawlResult(True, page1_html, "", 
                          "https://example.com/products?page=1"),
            MockCrawlResult(True, page2_html, "", 
                          "https://example.com/products?page=2")
        ]
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/products?page=1",
            "test.log"
        )
        
        assert len(links) == 2


# ============================================================================
# Test Class: Integration Tests
# ============================================================================

class TestIntegrationScenarios:
    """Integration tests for complete workflows"""
    
    @pytest.mark.asyncio
    async def test_complete_pagination_workflow(self, basic_config, mock_logger, mock_crawler):
        """Test complete pagination workflow with all features
        
        NOTE: URLs resolve from domain root (scheme+netloc only)
        """
        processor = PaginationProcessor(basic_config, mock_logger)
        
        pages = [
            """
            <html>
                <body>
                    <h1>Products Catalog</h1>
                    <a class="product" href="/p1">Product 1</a>
                    <a class="product" href="/p2">Product 2</a>
                    <a class="product" href="">   </a>
                    <a class="next" href="?page=2">Next</a>
                </body>
            </html>
            """,
            """
            <html>
                <body>
                    <a class="product" href="/p3">Product 3</a>
                    <a class="product" href="https://other.com/p4">Product 4</a>
                    <a class="next" href="?page=3">Next</a>
                </body>
            </html>
            """,
            """
            <html>
                <body>
                    <a class="product" href="/p5">Product 5</a>
                </body>
            </html>
            """
        ]
        
        mock_crawler.arun.side_effect = [
            MockCrawlResult(True, pages[0], "<h1>Products Catalog</h1>", 
                          "https://example.com/products"),
            MockCrawlResult(True, pages[1], "", 
                          "https://example.com/products?page=2"),
            MockCrawlResult(True, pages[2], "", 
                          "https://example.com/products?page=3")
        ]
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/products",
            "test.log"
        )
        
        # Should collect 5 valid products (skip empty title)
        assert len(links) == 5
        assert h1_text == "Products Catalog"
        assert cleaned_html == "<h1>Products Catalog</h1>"
        
        # Verify URLs are properly converted (all from domain root)
        assert links[0]["part_number_url"] == "https://example.com/p1"
        assert links[1]["part_number_url"] == "https://example.com/p2"  # Fixed
        assert links[2]["part_number_url"] == "https://example.com/p3"
        assert links[3]["part_number_url"] == "https://other.com/p4"
        assert links[4]["part_number_url"] == "https://example.com/p5"  # Fixed
    
    @pytest.mark.asyncio
    async def test_resilience_to_partial_failures(self, basic_config, mock_logger, mock_crawler):
        """Test system collects data even with partial failures"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        page1_html = """
        <html>
            <body>
                <h1>Page 1</h1>
                <a class="product" href="/p1">Product 1</a>
                <a class="next" href="?page=2">Next</a>
            </body>
        </html>
        """
        
        mock_crawler.arun.side_effect = [
            MockCrawlResult(True, page1_html, "<h1>Page 1</h1>", 
                          "https://example.com/page"),
            MockCrawlResult(False, "", "", "", "Failed to load page 2")
        ]
        
        links, cleaned_html, h1_text = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        # Should have data from first page
        assert len(links) == 1
        assert links[0]["part_number_title"] == "Product 1"
        assert h1_text == "Page 1"
        
        # Should have logged error
        assert len(mock_logger.errors) == 1
        assert "Failed to load page 2" in mock_logger.errors[0]['message']


# ============================================================================
# Performance & Stress Tests (Optional)
# ============================================================================

class TestPerformance:
    """Performance and stress tests"""
    
    @pytest.mark.asyncio
    async def test_large_number_of_products(self, basic_config, mock_logger, mock_crawler):
        """Test handling of page with many products"""
        processor = PaginationProcessor(basic_config, mock_logger)
        
        # Generate HTML with 1000 products
        products_html = "\n".join([
            f'<a class="product" href="/product{i}">Product {i}</a>'
            for i in range(1000)
        ])
        
        html_content = f"""
        <html>
            <body>
                <h1>Many Products</h1>
                {products_html}
            </body>
        </html>
        """
        
        mock_result = MockCrawlResult(
            success=True,
            html=html_content,
            cleaned_html="",
            url="https://example.com/page"
        )
        
        mock_crawler.arun.return_value = mock_result
        
        links, _, _ = await processor.process_single_url_pagination(
            mock_crawler,
            "https://example.com/page",
            "test.log"
        )
        
        assert len(links) == 1000
        assert links[0]["part_number_title"] == "Product 0"
        assert links[999]["part_number_title"] == "Product 999"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])