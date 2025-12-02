"""
Pytest test suite for file_handlers.py module.
Tests all file handling utilities including reading, saving, and organizing files.
"""
import os
import json
import pytest
from unittest.mock import Mock, patch, mock_open, MagicMock
from openpyxl import Workbook
from datetime import datetime
import tempfile
import shutil

# Adjust import path based on your project structure
from src.utils.file_handlers import (
    find_data_files,
    clean_filename,
    save_json_backup,
    log_extraction_result,
    is_already_extracted
)


class TestFindDataFiles:
    """Tests for find_data_files function."""
    
    def test_find_misumi_style_structure(self, tmp_path):
        """Test finding HTML files in MISUMI-style directory structure."""
        # Create MISUMI-style structure: crawled_results/category/product/cleaned_html/*.html
        base_dir = tmp_path / "crawled_results"
        category_dir = base_dir / "category1"
        product_dir = category_dir / "product1"
        cleaned_dir = product_dir / "cleaned_html"
        cleaned_dir.mkdir(parents=True)
        
        # Create HTML files
        (cleaned_dir / "file1.html").write_text("<html></html>")
        (cleaned_dir / "file2.html").write_text("<html></html>")
        
        # Create a non-HTML file that should be ignored
        (cleaned_dir / "readme.txt").write_text("test")
        
        html_files = find_data_files(str(base_dir), "cleaned_html")
        
        assert len(html_files) == 2
        assert all(f.endswith(".html") for f in html_files)
        assert all("cleaned_html" in f for f in html_files)
    
    def test_find_nsk_style_structure(self, tmp_path):
        """Test finding HTML files in NSK-style directory structure."""
        # Create NSK-style structure: crawled_results/category/*.html
        base_dir = tmp_path / "crawled_results"
        category_dir = base_dir / "category1"
        category_dir.mkdir(parents=True)
        
        # Create HTML files directly in category folder
        (category_dir / "product1.html").write_text("<html></html>")
        (category_dir / "product2.html").write_text("<html></html>")
        
        html_files = find_data_files(str(base_dir), "cleaned_html")
        
        assert len(html_files) == 2
        assert all(f.endswith(".html") for f in html_files)
    
    def test_find_mixed_structure(self, tmp_path):
        """Test finding HTML files in mixed directory structures."""
        base_dir = tmp_path / "crawled_results"
        
        # MISUMI-style
        misumi_dir = base_dir / "category1" / "product1" / "cleaned_html"
        misumi_dir.mkdir(parents=True)
        (misumi_dir / "file1.html").write_text("<html></html>")
        
        # NSK-style
        nsk_dir = base_dir / "category2"
        nsk_dir.mkdir(parents=True)
        (nsk_dir / "file2.html").write_text("<html></html>")
        
        html_files = find_data_files(str(base_dir), "cleaned_html")
        
        assert len(html_files) == 2
    
    def test_empty_directory(self, tmp_path):
        """Test with empty directory."""
        base_dir = tmp_path / "crawled_results"
        base_dir.mkdir()
        
        html_files = find_data_files(str(base_dir), "cleaned_html")
        
        assert html_files == []
    
    def test_no_html_files(self, tmp_path):
        """Test directory with no HTML files."""
        base_dir = tmp_path / "crawled_results"
        category_dir = base_dir / "category1"
        category_dir.mkdir(parents=True)
        
        (category_dir / "readme.txt").write_text("test")
        (category_dir / "data.json").write_text("{}")
        
        html_files = find_data_files(str(base_dir), "cleaned_html")
        
        assert html_files == []


class TestCleanFilename:
    """Tests for clean_filename function."""
    
    def test_clean_invalid_characters(self):
        """Test removal of invalid filename characters."""
        filename = 'file<name>with:invalid"chars/test\\file|name?*end'
        cleaned = clean_filename(filename)
        
        assert '<' not in cleaned
        assert '>' not in cleaned
        assert ':' not in cleaned
        assert '"' not in cleaned
        assert '/' not in cleaned
        assert '\\' not in cleaned
        assert '|' not in cleaned
        assert '?' not in cleaned
        assert '*' not in cleaned
        assert cleaned == 'file_name_with_invalid_chars_test_file_name__end'
    
    def test_clean_with_whitespace(self):
        """Test cleaning filename with leading/trailing whitespace."""
        filename = '  filename with spaces  '
        cleaned = clean_filename(filename)
        
        assert cleaned == 'filename with spaces'
        assert not cleaned.startswith(' ')
        assert not cleaned.endswith(' ')
    
    def test_clean_japanese_characters(self):
        """Test that Japanese characters are preserved."""
        filename = 'ファイル名_テスト'
        cleaned = clean_filename(filename)
        
        assert cleaned == 'ファイル名_テスト'
    
    def test_clean_already_valid_filename(self):
        """Test cleaning an already valid filename."""
        filename = 'valid_filename_123.html'
        cleaned = clean_filename(filename)
        
        assert cleaned == filename
    
    def test_clean_empty_string(self):
        """Test cleaning empty string."""
        cleaned = clean_filename('')
        assert cleaned == ''


class TestSaveJsonBackup:
    """Tests for save_json_backup function."""
    
    def test_save_new_json_file(self, tmp_path):
        """Test saving data to a new JSON file."""
        data = {"part_number": "TEST-123", "specs": {"weight": "10kg"}}
        parent_category = "category1"
        product_series = "series1"
        
        result = save_json_backup(data, parent_category, product_series, str(tmp_path))
        
        assert result is True
        
        json_path = tmp_path / "category1" / "series1.json"
        assert json_path.exists()
        
        with open(json_path, 'r', encoding='utf-8') as f:
            saved_data = json.load(f)
        
        assert isinstance(saved_data, list)
        assert len(saved_data) == 1
        assert saved_data[0] == data
    
    def test_append_to_existing_json(self, tmp_path):
        """Test appending data to an existing JSON file."""
        parent_category = "category1"
        product_series = "series1"
        
        # Save first entry
        data1 = {"part_number": "TEST-123"}
        save_json_backup(data1, parent_category, product_series, str(tmp_path))
        
        # Append second entry
        data2 = {"part_number": "TEST-456"}
        result = save_json_backup(data2, parent_category, product_series, str(tmp_path))
        
        assert result is True
        
        json_path = tmp_path / "category1" / "series1.json"
        with open(json_path, 'r', encoding='utf-8') as f:
            saved_data = json.load(f)
        
        assert len(saved_data) == 2
        assert saved_data[0] == data1
        assert saved_data[1] == data2
    
    def test_save_with_breadcrumb_path(self, tmp_path):
        """Test saving with breadcrumb path as parent category."""
        data = {"part_number": "TEST-123"}
        parent_category = "Bearing_Accessories/Nut"
        product_series = "series1"
        
        result = save_json_backup(data, parent_category, product_series, str(tmp_path))
        
        assert result is True
        
        json_path = tmp_path / "Bearing_Accessories" / "Nut" / "series1.json"
        assert json_path.exists()
    
    def test_save_with_invalid_filename_characters(self, tmp_path):
        """Test saving with invalid characters in product series name."""
        data = {"part_number": "TEST-123"}
        parent_category = "category1"
        product_series = "series:with<invalid>chars"
        
        result = save_json_backup(data, parent_category, product_series, str(tmp_path))
        
        assert result is True
        
        # Check that invalid chars were cleaned
        json_path = tmp_path / "category1" / "series_with_invalid_chars.json"
        assert json_path.exists()
    
    def test_save_with_corrupted_json(self, tmp_path):
        """Test handling corrupted JSON file."""
        parent_category = "category1"
        product_series = "series1"
        
        # Create corrupted JSON file
        json_dir = tmp_path / "category1"
        json_dir.mkdir()
        json_path = json_dir / "series1.json"
        json_path.write_text("{ corrupted json")
        
        # Should handle corrupted file and create new list
        data = {"part_number": "TEST-123"}
        result = save_json_backup(data, parent_category, product_series, str(tmp_path))
        
        assert result is True
        
        with open(json_path, 'r', encoding='utf-8') as f:
            saved_data = json.load(f)
        
        assert isinstance(saved_data, list)
        assert len(saved_data) == 1
    
    def test_save_with_non_list_json(self, tmp_path):
        """Test converting non-list JSON to list."""
        parent_category = "category1"
        product_series = "series1"
        
        # Create JSON file with dict instead of list
        json_dir = tmp_path / "category1"
        json_dir.mkdir()
        json_path = json_dir / "series1.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump({"old": "data"}, f)
        
        # Should convert to list and append
        data = {"part_number": "TEST-123"}
        result = save_json_backup(data, parent_category, product_series, str(tmp_path))
        
        assert result is True
        
        with open(json_path, 'r', encoding='utf-8') as f:
            saved_data = json.load(f)
        
        assert isinstance(saved_data, list)
        assert len(saved_data) == 2
    
    @patch('src.utils.file_handlers.logging.getLogger')
    def test_save_with_exception(self, mock_logger, tmp_path):
        """Test error handling when save fails."""
        # Use invalid path to trigger exception
        result = save_json_backup({}, "cat", "series", "/invalid/path/\x00/test")
        
        assert result is False
        mock_logger.return_value.error.assert_called()


class TestLogExtractionResult:
    """Tests for log_extraction_result function."""
    
    def test_create_new_log_file(self, tmp_path):
        """Test creating a new log file."""
        log_file = tmp_path / "logs" / "test.xlsx"
        
        log_extraction_result(
            str(log_file),
            "Series1",
            "file1.html",
            "Success",
            "PART-123",
            10
        )
        
        assert log_file.exists()
    
    def test_log_successful_extraction(self, tmp_path):
        """Test logging successful extraction."""
        log_file = tmp_path / "test.xlsx"
        
        log_extraction_result(
            str(log_file),
            "Series1",
            "file1.html",
            "Success",
            "PART-123",
            10
        )
        
        # Verify log content
        wb = Workbook()
        wb = pytest.importorskip("openpyxl").load_workbook(str(log_file))
        ws = wb["Series1"]
        
        # Check header
        assert ws['A1'].value == 'Timestamp'
        assert ws['B1'].value == 'Filename'
        assert ws['C1'].value == 'Status'
        
        # Check data
        assert ws['B2'].value == 'file1.html'
        assert ws['C2'].value == 'Success'
        assert ws['D2'].value == 'PART-123'
        assert ws['E2'].value == 10
    
    def test_log_failed_extraction(self, tmp_path):
        """Test logging failed extraction."""
        log_file = tmp_path / "test.xlsx"
        
        log_extraction_result(
            str(log_file),
            "Series1",
            "file1.html",
            "Failed",
            error_msg="Parse error"
        )
        
        wb = pytest.importorskip("openpyxl").load_workbook(str(log_file))
        ws = wb["Series1"]
        
        assert ws['C2'].value == 'Failed'
        assert ws['F2'].value == 'Parse error'
    
    def test_log_multiple_entries_same_sheet(self, tmp_path):
        """Test logging multiple entries to the same sheet."""
        log_file = tmp_path / "test.xlsx"
        
        log_extraction_result(str(log_file), "Series1", "file1.html", "Success", "PART-123", 10)
        log_extraction_result(str(log_file), "Series1", "file2.html", "Success", "PART-456", 15)
        
        wb = pytest.importorskip("openpyxl").load_workbook(str(log_file))
        ws = wb["Series1"]
        
        assert ws['B2'].value == 'file1.html'
        assert ws['B3'].value == 'file2.html'
    
    def test_log_multiple_sheets(self, tmp_path):
        """Test logging to multiple sheets (different series)."""
        log_file = tmp_path / "test.xlsx"
        
        log_extraction_result(str(log_file), "Series1", "file1.html", "Success", "PART-123", 10)
        log_extraction_result(str(log_file), "Series2", "file2.html", "Success", "PART-456", 15)
        
        wb = pytest.importorskip("openpyxl").load_workbook(str(log_file))
        
        assert "Series1" in wb.sheetnames
        assert "Series2" in wb.sheetnames
    
    def test_clean_invalid_sheet_name_characters(self, tmp_path):
        """Test that invalid Excel sheet name characters are cleaned."""
        log_file = tmp_path / "test.xlsx"
        
        # Sheet names can't contain: \ / ? * [ ]
        log_extraction_result(
            str(log_file),
            "Series[1]/Test\\Name?*",
            "file1.html",
            "Success"
        )
        
        wb = pytest.importorskip("openpyxl").load_workbook(str(log_file))
        
        # Should have cleaned the invalid characters
        cleaned_name = "Series_1__Test_Name__"
        assert cleaned_name in wb.sheetnames
    
    @patch('src.utils.file_handlers.logging.getLogger')
    def test_log_with_exception(self, mock_logger, tmp_path):
        """Test error handling when logging fails."""
        # This should not raise an exception
        log_extraction_result(
            "/invalid/path/\x00/test.xlsx",
            "Series1",
            "file1.html",
            "Success"
        )
        
        mock_logger.return_value.error.assert_called()


class TestIsAlreadyExtracted:
    """Tests for is_already_extracted function."""
    
    def test_file_not_extracted_no_log(self, tmp_path):
        """Test when log file doesn't exist."""
        log_file = tmp_path / "nonexistent.xlsx"
        
        result = is_already_extracted(str(log_file), "file1.html")
        
        assert result is False
    
    def test_file_already_extracted(self, tmp_path):
        """Test when file was already successfully extracted."""
        log_file = tmp_path / "test.xlsx"
        
        # Log a successful extraction
        log_extraction_result(
            str(log_file),
            "Series1",
            "file1.html",
            "Success",
            "PART-123",
            10
        )
        
        result = is_already_extracted(str(log_file), "file1.html")
        
        assert result is True
    
    def test_file_extraction_failed(self, tmp_path):
        """Test when file extraction failed (not considered extracted)."""
        log_file = tmp_path / "test.xlsx"
        
        # Log a failed extraction
        log_extraction_result(
            str(log_file),
            "Series1",
            "file1.html",
            "Failed",
            error_msg="Parse error"
        )
        
        result = is_already_extracted(str(log_file), "file1.html")
        
        assert result is False
    
    def test_file_not_in_log(self, tmp_path):
        """Test when file is not in the log."""
        log_file = tmp_path / "test.xlsx"
        
        # Log a different file
        log_extraction_result(
            str(log_file),
            "Series1",
            "other_file.html",
            "Success",
            "PART-123",
            10
        )
        
        result = is_already_extracted(str(log_file), "file1.html")
        
        assert result is False
    
    def test_file_in_multiple_sheets(self, tmp_path):
        """Test finding file across multiple sheets."""
        log_file = tmp_path / "test.xlsx"
        
        # Log to multiple sheets
        log_extraction_result(str(log_file), "Series1", "other.html", "Success")
        log_extraction_result(str(log_file), "Series2", "file1.html", "Success")
        
        result = is_already_extracted(str(log_file), "file1.html")
        
        assert result is True
    
    @patch('src.utils.file_handlers.logging.getLogger')
    def test_check_with_exception(self, mock_logger, tmp_path):
        """Test error handling when checking log fails."""
        result = is_already_extracted("/invalid/path/test.xlsx", "file1.html")
        
        assert result is False


# Fixtures
@pytest.fixture
def sample_data():
    """Sample data for testing."""
    return {
        "part_number": "TEST-123",
        "specifications": {
            "weight": "10kg",
            "dimensions": "100x200x300mm"
        },
        "price": "$99.99"
    }


@pytest.fixture
def temp_dir():
    """Create and cleanup temporary directory."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


# Integration tests
class TestIntegration:
    """Integration tests for file handling workflow."""
    
    def test_complete_workflow(self, tmp_path):
        """Test complete file handling workflow."""
        # Setup directory structure
        crawled_dir = tmp_path / "crawled_results"
        category_dir = crawled_dir / "category1" / "product1" / "cleaned_html"
        category_dir.mkdir(parents=True)
        
        # Create HTML file
        html_file = category_dir / "test.html"
        html_file.write_text("<html></html>")
        
        # Find files
        found_files = find_data_files(str(crawled_dir), "cleaned_html")
        assert len(found_files) == 1
        
        # Save JSON backup
        data = {"part_number": "TEST-123", "specs": {"weight": "10kg"}}
        json_dir = tmp_path / "json_backup"
        save_result = save_json_backup(data, "category1", "product1", str(json_dir))
        assert save_result is True
        
        # Log extraction
        log_file = tmp_path / "logs" / "category1.xlsx"
        log_extraction_result(
            str(log_file),
            "product1",
            "test.html",
            "Success",
            "TEST-123",
            1
        )
        
        # Check if extracted
        is_extracted = is_already_extracted(str(log_file), "test.html")
        assert is_extracted is True
        
        # Try to check again (should skip)
        is_extracted_again = is_already_extracted(str(log_file), "test.html")
        assert is_extracted_again is True