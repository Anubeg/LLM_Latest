"""
Pytest test suite for image_reader.py module.
Tests image metadata reading functionality from .txt files.
"""

import os
import pytest
from unittest.mock import Mock, patch, mock_open, MagicMock
import logging

# Adjust import path based on your project structure
from src.utils.image_reader import (
    find_txt_file_for_product,
    read_image_data_from_txt
)


class TestFindTxtFileForProduct:
    """Tests for find_txt_file_for_product function."""
    
    def test_find_txt_file_success(self, tmp_path):
        """Test successfully finding a .txt file for a product series."""
        # Create directory structure
        crawled_dir = tmp_path / "crawled_results"
        product_dir = crawled_dir / "category1" / "product1"
        product_dir.mkdir(parents=True)
        
        # Create txt file with product series name
        product_series = "Loose Slot Tenons - DIN 6323"
        txt_file = product_dir / f"{product_series}.txt"
        txt_file.write_text("test content")
        
        result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is not None
        assert result == str(txt_file)
        assert product_series in result
    
    def test_find_txt_file_partial_match(self, tmp_path):
        """Test finding txt file with partial product series name match."""
        crawled_dir = tmp_path / "crawled_results"
        product_dir = crawled_dir / "category1"
        product_dir.mkdir(parents=True)
        
        product_series = "DIN 6323"
        txt_file = product_dir / f"Loose Slot Tenons - {product_series}.txt"
        txt_file.write_text("test content")
        
        result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is not None
        assert product_series in result
    
    def test_find_txt_file_nested_directories(self, tmp_path):
        """Test finding txt file in deeply nested directories."""
        crawled_dir = tmp_path / "crawled_results"
        nested_dir = crawled_dir / "cat1" / "cat2" / "cat3" / "product"
        nested_dir.mkdir(parents=True)
        
        product_series = "TestProduct"
        txt_file = nested_dir / f"{product_series}.txt"
        txt_file.write_text("test content")
        
        result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is not None
        assert str(txt_file) == result
    
    def test_find_txt_file_not_found(self, tmp_path, caplog):
        """Test when txt file is not found."""
        crawled_dir = tmp_path / "crawled_results"
        crawled_dir.mkdir()
        
        product_series = "NonExistentProduct"
        
        with caplog.at_level(logging.WARNING):
            result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is None
    
    def test_find_txt_file_not_found_misumi(self, tmp_path, caplog):
        """Test warning is logged for MISUMI products when txt file not found."""
        crawled_dir = tmp_path / "crawled_results_misumi"
        crawled_dir.mkdir()
        
        product_series = "TestProduct"
        
        with caplog.at_level(logging.WARNING):
            result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is None
        assert "No .txt file found" in caplog.text
        assert product_series in caplog.text
    
    def test_find_txt_file_not_found_nsk_no_warning(self, tmp_path, caplog):
        """Test no warning for NSK products (they don't need .txt files)."""
        crawled_dir = tmp_path / "crawled_results_nsk"
        crawled_dir.mkdir()
        
        product_series = "TestProduct"
        
        with caplog.at_level(logging.WARNING):
            result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is None
        # Should not log warning for NSK
        assert "No .txt file found" not in caplog.text
    
    def test_find_txt_file_ignores_non_txt_files(self, tmp_path):
        """Test that non-.txt files are ignored."""
        crawled_dir = tmp_path / "crawled_results"
        product_dir = crawled_dir / "category1"
        product_dir.mkdir(parents=True)
        
        product_series = "TestProduct"
        
        # Create non-txt files
        (product_dir / f"{product_series}.html").write_text("html")
        (product_dir / f"{product_series}.json").write_text("json")
        (product_dir / "other.txt").write_text("other")
        
        result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is None
    
    def test_find_txt_file_multiple_matches_returns_first(self, tmp_path):
        """Test that first matching txt file is returned when multiple exist."""
        crawled_dir = tmp_path / "crawled_results"
        dir1 = crawled_dir / "category1"
        dir2 = crawled_dir / "category2"
        dir1.mkdir(parents=True)
        dir2.mkdir(parents=True)
        
        product_series = "TestProduct"
        txt_file1 = dir1 / f"{product_series}.txt"
        txt_file2 = dir2 / f"{product_series}.txt"
        txt_file1.write_text("content1")
        txt_file2.write_text("content2")
        
        result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is not None
        assert result.endswith(".txt")
        assert product_series in result
    
    def test_find_txt_file_empty_directory(self, tmp_path):
        """Test with empty crawled_results directory."""
        crawled_dir = tmp_path / "crawled_results"
        crawled_dir.mkdir()
        
        result = find_txt_file_for_product("AnyProduct", str(crawled_dir))
        
        assert result is None
    
    @patch('src.utils.image_reader.logger')
    def test_find_txt_file_logs_info_on_success(self, mock_logger, tmp_path):
        """Test that info is logged when txt file is found."""
        crawled_dir = tmp_path / "crawled_results"
        product_dir = crawled_dir / "category1"
        product_dir.mkdir(parents=True)
        
        product_series = "TestProduct"
        txt_file = product_dir / f"{product_series}.txt"
        txt_file.write_text("content")
        
        result = find_txt_file_for_product(product_series, str(crawled_dir))
        
        assert result is not None
        mock_logger.info.assert_called_once()
        assert "Found .txt file" in mock_logger.info.call_args[0][0]


class TestReadImageDataFromTxt:
    """Tests for read_image_data_from_txt function."""
    
    def test_read_valid_txt_file(self, tmp_path):
        """Test reading a valid txt file with image metadata."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/image1.jpg
Image ALT: Product Image 1
---
Image SRC: https://example.com/image2.jpg
Image ALT: Product Image 2
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert 'image_alt' in result
        assert 'image_pass' in result
        assert len(result['image_alt']) == 2
        assert len(result['image_pass']) == 2
        assert result['image_alt'][0] == "Product Image 1"
        assert result['image_alt'][1] == "Product Image 2"
        assert result['image_pass'][0] == "https://example.com/image1.jpg"
        assert result['image_pass'][1] == "https://example.com/image2.jpg"
    
    def test_read_single_image_entry(self, tmp_path):
        """Test reading txt file with single image entry."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/single.jpg
Image ALT: Single Product Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert len(result['image_alt']) == 1
        assert len(result['image_pass']) == 1
        assert result['image_alt'][0] == "Single Product Image"
    
    def test_read_with_extra_whitespace(self, tmp_path):
        """Test reading txt file with extra whitespace."""
        txt_file = tmp_path / "test.txt"
        content = """
    Image SRC:    https://example.com/image.jpg   
    Image ALT:    Product Image   
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert len(result['image_alt']) == 1
        assert result['image_alt'][0] == "Product Image"
        assert result['image_pass'][0] == "https://example.com/image.jpg"
    
    def test_read_filters_ui_icons(self, tmp_path):
        """Test that UI icons and system images are filtered out."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: /system/_next/static/media/icon.svg
Image ALT: System Icon
---
Image SRC: https://example.com/heart-icon.png
Image ALT: Heart Icon
---
Image SRC: https://example.com/catalog-page-icon.png
Image ALT: Catalog Icon
---
Image SRC: https://example.com/cad-download-icon.png
Image ALT: CAD Download Icon
---
Image SRC: https://example.com/valid-product.jpg
Image ALT: Valid Product Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        # Only the valid product image should be included
        assert len(result['image_alt']) == 1
        assert len(result['image_pass']) == 1
        assert result['image_alt'][0] == "Valid Product Image"
        assert result['image_pass'][0] == "https://example.com/valid-product.jpg"
    
    def test_read_incomplete_entries_skipped(self, tmp_path):
        """Test that entries missing SRC or ALT are skipped."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/image1.jpg
---
Image ALT: Image without SRC
---
Image SRC: https://example.com/image2.jpg
Image ALT: Valid Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        # Only the complete entry should be included
        assert len(result['image_alt']) == 1
        assert len(result['image_pass']) == 1
        assert result['image_alt'][0] == "Valid Image"
    
    def test_read_empty_txt_file(self, tmp_path):
        """Test reading empty txt file."""
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("")
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert result['image_alt'] == []
        assert result['image_pass'] == []
    
    def test_read_txt_file_only_separators(self, tmp_path):
        """Test txt file with only separators."""
        txt_file = tmp_path / "test.txt"
        content = "---\n---\n---"
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert result['image_alt'] == []
        assert result['image_pass'] == []
    
    def test_read_txt_file_with_multiple_separators(self, tmp_path):
        """Test txt file with multiple consecutive separators."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/image1.jpg
Image ALT: Image 1
---
---
---
Image SRC: https://example.com/image2.jpg
Image ALT: Image 2
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert len(result['image_alt']) == 2
        assert len(result['image_pass']) == 2
    
    def test_read_txt_file_with_additional_text(self, tmp_path):
        """Test txt file with additional text that should be ignored."""
        txt_file = tmp_path / "test.txt"
        content = """
Some random text here
Image SRC: https://example.com/image.jpg
More random text
Image ALT: Product Image
Even more text that should be ignored
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert len(result['image_alt']) == 1
        assert len(result['image_pass']) == 1
    
    def test_read_txt_file_with_unicode_characters(self, tmp_path):
        """Test reading txt file with Unicode characters."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/製品画像.jpg
Image ALT: 製品イメージ図
"""
        txt_file.write_text(content, encoding='utf-8')
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert len(result['image_alt']) == 1
        assert result['image_alt'][0] == "製品イメージ図"
        assert "製品画像" in result['image_pass'][0]
    
    def test_read_txt_file_with_special_url_characters(self, tmp_path):
        """Test reading txt file with special URL characters."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/image.jpg?size=large&quality=high
Image ALT: Product Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        assert len(result['image_pass']) == 1
        assert "?" in result['image_pass'][0]
        assert "&" in result['image_pass'][0]
    
    @patch('src.utils.image_reader.logger')
    def test_read_logs_success(self, mock_logger, tmp_path):
        """Test that success is logged when reading txt file."""
        txt_file = tmp_path / "test.txt"
        content = """
Image SRC: https://example.com/image.jpg
Image ALT: Product Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        mock_logger.info.assert_called()
        log_message = mock_logger.info.call_args[0][0]
        assert "Extracted" in log_message
        assert "1" in log_message  # 1 image
    
    @patch('src.utils.image_reader.logger')
    def test_read_nonexistent_file(self, mock_logger, tmp_path):
        """Test error handling when file doesn't exist."""
        nonexistent_file = tmp_path / "nonexistent.txt"
        
        result = read_image_data_from_txt(str(nonexistent_file))
        
        # Should return empty lists
        assert result['image_alt'] == []
        assert result['image_pass'] == []
        
        # Should log error
        mock_logger.error.assert_called_once()
        assert "Error reading .txt file" in mock_logger.error.call_args[0][0]
    
    @patch('src.utils.image_reader.logger')
    def test_read_file_with_encoding_error(self, mock_logger, tmp_path):
        """Test error handling when file has encoding issues."""
        txt_file = tmp_path / "test.txt"
        # Write binary data that will cause encoding issues
        txt_file.write_bytes(b'\x80\x81\x82\x83')
        
        result = read_image_data_from_txt(str(txt_file))
        
        # Should return empty lists
        assert result['image_alt'] == []
        assert result['image_pass'] == []
        
        # Should log error
        mock_logger.error.assert_called()
    
    def test_read_case_sensitivity(self, tmp_path):
        """Test case sensitivity in parsing."""
        txt_file = tmp_path / "test.txt"
        content = """
image src: https://example.com/image.jpg
image alt: Product Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        # Should not match due to case sensitivity
        assert result['image_alt'] == []
        assert result['image_pass'] == []


class TestIntegration:
    """Integration tests for image_reader module."""
    
    def test_complete_workflow(self, tmp_path):
        """Test complete workflow from finding to reading txt file."""
        # Create directory structure
        crawled_dir = tmp_path / "crawled_results"
        product_dir = crawled_dir / "category1" / "product1"
        product_dir.mkdir(parents=True)
        
        # Create txt file with valid content
        product_series = "Test Product Series"
        txt_file = product_dir / f"{product_series}.txt"
        content = """
Image SRC: https://example.com/image1.jpg
Image ALT: Main Product Image
---
Image SRC: https://example.com/image2.jpg
Image ALT: Detail View
---
Image SRC: /system/_next/static/media/icon.svg
Image ALT: System Icon
"""
        txt_file.write_text(content)
        
        # Step 1: Find the txt file
        found_file = find_txt_file_for_product(product_series, str(crawled_dir))
        assert found_file is not None
        
        # Step 2: Read image data from found file
        image_data = read_image_data_from_txt(found_file)
        
        # Verify results
        assert len(image_data['image_alt']) == 2  # System icon filtered out
        assert len(image_data['image_pass']) == 2
        assert "Main Product Image" in image_data['image_alt']
        assert "Detail View" in image_data['image_alt']
    
    def test_workflow_file_not_found(self, tmp_path):
        """Test workflow when txt file is not found."""
        crawled_dir = tmp_path / "crawled_results"
        crawled_dir.mkdir()
        
        # Try to find non-existent product
        found_file = find_txt_file_for_product("NonExistent", str(crawled_dir))
        
        assert found_file is None
    
    def test_workflow_with_empty_txt_file(self, tmp_path):
        """Test workflow with empty txt file."""
        crawled_dir = tmp_path / "crawled_results"
        product_dir = crawled_dir / "category1"
        product_dir.mkdir(parents=True)
        
        product_series = "Empty Product"
        txt_file = product_dir / f"{product_series}.txt"
        txt_file.write_text("")
        
        found_file = find_txt_file_for_product(product_series, str(crawled_dir))
        assert found_file is not None
        
        image_data = read_image_data_from_txt(found_file)
        assert image_data['image_alt'] == []
        assert image_data['image_pass'] == []


# Fixtures
@pytest.fixture
def sample_txt_content():
    """Sample txt file content for testing."""
    return """
Image SRC: https://example.com/image1.jpg
Image ALT: Product Image 1
---
Image SRC: https://example.com/image2.jpg
Image ALT: Product Image 2
---
Image SRC: /system/_next/static/media/icon.svg
Image ALT: System Icon
"""


@pytest.fixture
def mock_logger():
    """Mock logger for testing."""
    with patch('src.utils.image_reader.logger') as mock:
        yield mock


# Parametrized tests
class TestFilterPatterns:
    """Parametrized tests for filter patterns."""
    
    @pytest.mark.parametrize("url,should_filter", [
        ("/system/_next/static/media/icon.svg", True),
        ("https://example.com/heart-icon.png", True),
        ("https://example.com/catalog-page.png", True),
        ("https://example.com/cad-download.png", True),
        ("https://example.com/product-image.jpg", False),
        ("https://example.com/bearing.png", False),
    ])
    def test_filter_patterns(self, tmp_path, url, should_filter):
        """Test various URL patterns for filtering."""
        txt_file = tmp_path / "test.txt"
        content = f"""
Image SRC: {url}
Image ALT: Test Image
"""
        txt_file.write_text(content)
        
        result = read_image_data_from_txt(str(txt_file))
        
        if should_filter:
            assert len(result['image_pass']) == 0
        else:
            assert len(result['image_pass']) == 1
            assert result['image_pass'][0] == url