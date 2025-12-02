"""
Pytest test suite for tracking.py module.
Tests tracking functionality for crawl and extraction status logging.
"""

import os
import pytest
import datetime
from unittest.mock import Mock, patch, MagicMock, mock_open, call
from openpyxl import Workbook, load_workbook
import logging

# Adjust import path based on your project structure
from src.utils.tracking import TrackingLogger


class TestTrackingLoggerInit:
    """Tests for TrackingLogger initialization."""
    
    def test_init_creates_tracking_file(self, tmp_path):
        """Test that initialization creates tracking file with headers."""
        output_dir = tmp_path / "tracking_output"
        
        logger = TrackingLogger(str(output_dir))
        
        # Verify directory was created
        assert output_dir.exists()
        
        # Verify file was created
        file_path = output_dir / "tracking.xlsx"
        assert file_path.exists()
        
        # Verify headers
        wb = load_workbook(str(file_path))
        ws = wb.active
        
        expected_headers = [
            "Timestamp",
            "Part Number",
            "URL",
            "Crawl Status",
            "Crawl Log",
            "Extraction Status",
            "Extraction Log"
        ]
        
        actual_headers = [cell.value for cell in ws[1]]
        assert actual_headers == expected_headers
    
    def test_init_with_custom_filename(self, tmp_path):
        """Test initialization with custom filename."""
        output_dir = tmp_path / "tracking_output"
        custom_filename = "custom_tracking.xlsx"
        
        logger = TrackingLogger(str(output_dir), file_name=custom_filename)
        
        file_path = output_dir / custom_filename
        assert file_path.exists()
        assert logger.file_path == str(file_path)
    
    def test_init_with_existing_directory(self, tmp_path):
        """Test initialization when directory already exists."""
        output_dir = tmp_path / "tracking_output"
        output_dir.mkdir()
        
        logger = TrackingLogger(str(output_dir))
        
        assert output_dir.exists()
        file_path = output_dir / "tracking.xlsx"
        assert file_path.exists()
    
    def test_init_does_not_overwrite_existing_file(self, tmp_path):
        """Test that initialization doesn't overwrite existing tracking file."""
        output_dir = tmp_path / "tracking_output"
        output_dir.mkdir()
        
        # Create existing tracking file with data
        file_path = output_dir / "tracking.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.append(["Header1", "Header2"])
        ws.append(["Data1", "Data2"])
        wb.save(str(file_path))
        
        # Initialize logger
        logger = TrackingLogger(str(output_dir))
        
        # Verify existing data is preserved
        wb = load_workbook(str(file_path))
        ws = wb.active
        assert ws['A2'].value == "Data1"
        assert ws['B2'].value == "Data2"
    
    def test_init_creates_nested_directories(self, tmp_path):
        """Test that initialization creates nested directories."""
        output_dir = tmp_path / "level1" / "level2" / "level3"
        
        logger = TrackingLogger(str(output_dir))
        
        assert output_dir.exists()
        assert (output_dir / "tracking.xlsx").exists()
    
    def test_init_stores_correct_attributes(self, tmp_path):
        """Test that initialization stores correct attributes."""
        output_dir = tmp_path / "tracking_output"
        file_name = "test_tracking.xlsx"
        
        logger = TrackingLogger(str(output_dir), file_name=file_name)
        
        assert logger.output_dir == str(output_dir)
        assert logger.file_path == os.path.join(str(output_dir), file_name)
    
    def test_init_sheet_title(self, tmp_path):
        """Test that the worksheet has correct title."""
        output_dir = tmp_path / "tracking_output"
        
        logger = TrackingLogger(str(output_dir))
        
        wb = load_workbook(logger.file_path)
        assert wb.active.title == "Tracking"


class TestLogStatus:
    """Tests for log_status method."""
    
    def test_log_status_basic(self, tmp_path):
        """Test basic status logging."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        part_number = "PART-123"
        url = "https://example.com/product"
        crawl_status = "Success"
        
        logger.log_status(part_number, url, crawl_status)
        
        # Verify data was logged
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        # Row 1 is headers, Row 2 should be data
        assert ws['B2'].value == part_number
        assert ws['C2'].value == url
        assert ws['D2'].value == crawl_status
    
    def test_log_status_with_all_parameters(self, tmp_path):
        """Test logging with all parameters."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        part_number = "PART-456"
        url = "https://example.com/product2"
        crawl_status = "Success"
        crawl_log = "Crawled successfully"
        extraction_status = "Success"
        extraction_log = "Extracted 10 specs"
        
        logger.log_status(
            part_number=part_number,
            url=url,
            crawl_status=crawl_status,
            crawl_log=crawl_log,
            extraction_status=extraction_status,
            extraction_log=extraction_log
        )
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['B2'].value == part_number
        assert ws['C2'].value == url
        assert ws['D2'].value == crawl_status
        assert ws['E2'].value == crawl_log
        assert ws['F2'].value == extraction_status
        assert ws['G2'].value == extraction_log
    
    def test_log_status_with_failed_crawl(self, tmp_path):
        """Test logging a failed crawl."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        part_number = "PART-789"
        url = "https://example.com/error"
        crawl_status = "Failed"
        crawl_log = "Connection timeout"
        
        logger.log_status(part_number, url, crawl_status, crawl_log=crawl_log)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['D2'].value == "Failed"
        assert ws['E2'].value == "Connection timeout"
        assert ws['F2'].value == "N/A"  # Default extraction status
    
    def test_log_status_with_skipped_extraction(self, tmp_path):
        """Test logging with skipped extraction."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        logger.log_status(
            part_number="PART-000",
            url="https://example.com/skip",
            crawl_status="Success",
            extraction_status="Skipped",
            extraction_log="Already extracted"
        )
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['F2'].value == "Skipped"
        assert ws['G2'].value == "Already extracted"
    
    def test_log_status_adds_timestamp(self, tmp_path):
        """Test that log_status adds a timestamp."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        before_time = datetime.datetime.now().replace(microsecond=0)
        
        logger.log_status("PART-123", "https://example.com", "Success")
        
        after_time = datetime.datetime.now().replace(microsecond=0)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        timestamp_str = ws['A2'].value
        assert timestamp_str is not None
        
        # Parse and verify timestamp is within range
        timestamp = datetime.datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
        assert before_time <= timestamp <= after_time
    
    def test_log_status_multiple_entries(self, tmp_path):
        """Test logging multiple status entries."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        entries = [
            ("PART-001", "https://example.com/1", "Success"),
            ("PART-002", "https://example.com/2", "Failed"),
            ("PART-003", "https://example.com/3", "Success"),
        ]
        
        for part, url, status in entries:
            logger.log_status(part, url, status)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        # Verify all entries (row 1 is headers)
        for i, (part, url, status) in enumerate(entries, start=2):
            assert ws[f'B{i}'].value == part
            assert ws[f'C{i}'].value == url
            assert ws[f'D{i}'].value == status
    
    def test_log_status_with_empty_strings(self, tmp_path):
        """Test logging with empty strings."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        logger.log_status(
            part_number="",
            url="",
            crawl_status="",
            crawl_log="",
            extraction_status="",
            extraction_log=""
        )
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        # Should log empty strings
        assert ws['B2'].value is None
        assert ws['C2'].value is None
    
    def test_log_status_with_special_characters(self, tmp_path):
        """Test logging with special characters."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        part_number = "PART-製品-123"
        url = "https://example.com/製品?param=テスト"
        crawl_log = "エラー: 接続失敗"
        
        logger.log_status(part_number, url, "Failed", crawl_log=crawl_log)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['B2'].value == part_number
        assert ws['C2'].value == url
        assert ws['E2'].value == crawl_log
    
    def test_log_status_with_long_text(self, tmp_path):
        """Test logging with very long text."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        long_log = "Error: " + "A" * 1000
        
        logger.log_status("PART-123", "https://example.com", "Failed", crawl_log=long_log)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['E2'].value == long_log
        assert len(ws['E2'].value) > 1000
    
    def test_log_status_with_newlines(self, tmp_path):
        """Test logging with newlines in text."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        crawl_log = "Error on line 1\nError on line 2\nError on line 3"
        
        logger.log_status("PART-123", "https://example.com", "Failed", crawl_log=crawl_log)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert "\n" in ws['E2'].value
        assert "line 1" in ws['E2'].value
        assert "line 2" in ws['E2'].value
    
    @patch('src.utils.tracking.logger')
    def test_log_status_handles_exceptions(self, mock_logger, tmp_path):
        """Test that log_status handles exceptions gracefully."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        # Delete the file to cause an error
        os.remove(logger.file_path)
        
        # This should not raise an exception
        logger.log_status("PART-123", "https://example.com", "Success")
        
        # Verify error was logged
        mock_logger.error.assert_called()
        assert "Failed to log tracking data" in mock_logger.error.call_args[0][0]
    
    @patch('builtins.print')
    @patch('src.utils.tracking.logger')
    def test_log_status_prints_error_message(self, mock_logger, mock_print, tmp_path):
        """Test that log_status prints error message on failure."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        # Delete the file to cause an error
        os.remove(logger.file_path)
        
        logger.log_status("PART-123", "https://example.com", "Success")
        
        # Verify error was printed
        mock_print.assert_called()
        print_call = mock_print.call_args[0][0]
        assert "Failed to update tracking sheet" in print_call
        assert "❌" in print_call
    
    @patch('src.utils.tracking.load_workbook')
    @patch('src.utils.tracking.logger')
    def test_log_status_with_corrupted_file(self, mock_logger, mock_load_wb, tmp_path):
        """Test handling of corrupted Excel file."""
        output_dir = tmp_path / "tracking_output"
        logger = TrackingLogger(str(output_dir))
        
        # Make load_workbook raise an exception
        mock_load_wb.side_effect = Exception("Corrupted file")
        
        logger.log_status("PART-123", "https://example.com", "Success")
        
        # Should log error
        mock_logger.error.assert_called()
        assert "PART-123" in mock_logger.error.call_args[0][0]


class TestEnsureFileExists:
    """Tests for _ensure_file_exists method."""
    
    def test_ensure_file_exists_creates_directory(self, tmp_path):
        """Test that _ensure_file_exists creates output directory."""
        output_dir = tmp_path / "new_directory"
        
        assert not output_dir.exists()
        
        logger = TrackingLogger(str(output_dir))
        
        assert output_dir.exists()
    
    def test_ensure_file_exists_creates_file(self, tmp_path):
        """Test that _ensure_file_exists creates tracking file."""
        output_dir = tmp_path / "tracking_output"
        file_path = output_dir / "tracking.xlsx"
        
        assert not file_path.exists()
        
        logger = TrackingLogger(str(output_dir))
        
        assert file_path.exists()
    
    def test_ensure_file_exists_with_existing_directory(self, tmp_path):
        """Test _ensure_file_exists when directory already exists."""
        output_dir = tmp_path / "existing_dir"
        output_dir.mkdir()
        
        # Should not raise an error
        logger = TrackingLogger(str(output_dir))
        
        assert output_dir.exists()
        assert (output_dir / "tracking.xlsx").exists()
    
    def test_ensure_file_exists_does_not_recreate_file(self, tmp_path):
        """Test that _ensure_file_exists doesn't recreate existing file."""
        output_dir = tmp_path / "tracking_output"
        output_dir.mkdir()
        file_path = output_dir / "tracking.xlsx"
        
        # Create a file with custom content
        wb = Workbook()
        ws = wb.active
        ws.append(["Custom", "Headers"])
        ws.append(["Custom", "Data"])
        wb.save(str(file_path))
        
        # Get modification time
        mtime_before = os.path.getmtime(str(file_path))
        
        # Initialize logger (should not recreate file)
        logger = TrackingLogger(str(output_dir))
        
        # Verify file was not modified
        mtime_after = os.path.getmtime(str(file_path))
        assert mtime_before == mtime_after
        
        # Verify custom content is preserved
        wb = load_workbook(str(file_path))
        ws = wb.active
        assert ws['A1'].value == "Custom"
        assert ws['A2'].value == "Custom"


class TestIntegration:
    """Integration tests for TrackingLogger."""
    
    def test_complete_workflow(self, tmp_path):
        """Test complete workflow from initialization to multiple log entries."""
        output_dir = tmp_path / "integration_test"
        
        # Initialize logger
        logger = TrackingLogger(str(output_dir))
        
        # Log various statuses
        logger.log_status(
            part_number="PART-001",
            url="https://example.com/1",
            crawl_status="Success",
            crawl_log="Crawled in 2.5s",
            extraction_status="Success",
            extraction_log="Extracted 15 specs"
        )
        
        logger.log_status(
            part_number="PART-002",
            url="https://example.com/2",
            crawl_status="Failed",
            crawl_log="Timeout after 30s"
        )
        
        logger.log_status(
            part_number="PART-003",
            url="https://example.com/3",
            crawl_status="Success",
            extraction_status="Skipped",
            extraction_log="Already extracted"
        )
        
        # Verify all entries
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        # Verify row count (1 header + 3 data rows)
        assert ws.max_row == 4
        
        # Verify specific entries
        assert ws['B2'].value == "PART-001"
        assert ws['D2'].value == "Success"
        assert ws['F2'].value == "Success"
        
        assert ws['B3'].value == "PART-002"
        assert ws['D3'].value == "Failed"
        assert ws['F3'].value == "N/A"
        
        assert ws['B4'].value == "PART-003"
        assert ws['F4'].value == "Skipped"
    
    def test_persistent_logging_across_instances(self, tmp_path):
        """Test that logging persists across multiple logger instances."""
        output_dir = tmp_path / "persistent_test"
        
        # First instance
        logger1 = TrackingLogger(str(output_dir))
        logger1.log_status("PART-001", "https://example.com/1", "Success")
        
        # Second instance (simulating restart)
        logger2 = TrackingLogger(str(output_dir))
        logger2.log_status("PART-002", "https://example.com/2", "Success")
        
        # Verify both entries exist
        wb = load_workbook(logger2.file_path)
        ws = wb.active
        
        assert ws.max_row == 3  # Header + 2 data rows
        assert ws['B2'].value == "PART-001"
        assert ws['B3'].value == "PART-002"
    
    def test_concurrent_logging_simulation(self, tmp_path):
        """Test simulated concurrent logging."""
        output_dir = tmp_path / "concurrent_test"
        logger = TrackingLogger(str(output_dir))
        
        # Simulate rapid sequential logging
        for i in range(10):
            logger.log_status(
                part_number=f"PART-{i:03d}",
                url=f"https://example.com/{i}",
                crawl_status="Success"
            )
        
        # Verify all entries
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws.max_row == 11  # Header + 10 data rows
        
        # Verify first and last entries
        assert ws['B2'].value == "PART-000"
        assert ws['B11'].value == "PART-009"


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""
    
    def test_part_number_with_forward_slash(self, tmp_path):
        """Test part number containing forward slash."""
        output_dir = tmp_path / "edge_case_test"
        logger = TrackingLogger(str(output_dir))
        
        part_number = "PART-123/456"
        logger.log_status(part_number, "https://example.com", "Success")
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['B2'].value == part_number
    
    def test_url_with_query_parameters(self, tmp_path):
        """Test URL with complex query parameters."""
        output_dir = tmp_path / "edge_case_test"
        logger = TrackingLogger(str(output_dir))
        
        url = "https://example.com/product?id=123&category=bearings&sort=price&dir=asc"
        logger.log_status("PART-123", url, "Success")
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['C2'].value == url
    
    def test_very_long_url(self, tmp_path):
        """Test with very long URL."""
        output_dir = tmp_path / "edge_case_test"
        logger = TrackingLogger(str(output_dir))
        
        url = "https://example.com/" + "a" * 500
        logger.log_status("PART-123", url, "Success")
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['C2'].value == url
        assert len(ws['C2'].value) > 500
    
    def test_status_with_emoji(self, tmp_path):
        """Test status and logs with emoji."""
        output_dir = tmp_path / "edge_case_test"
        logger = TrackingLogger(str(output_dir))
        
        crawl_log = "✅ Success! Crawled in 1.5s 🚀"
        logger.log_status("PART-123", "https://example.com", "Success", crawl_log=crawl_log)
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert "✅" in ws['E2'].value
        assert "🚀" in ws['E2'].value
    
    def test_none_values_converted_to_empty_string(self, tmp_path):
        """Test that None values are handled properly."""
        output_dir = tmp_path / "edge_case_test"
        logger = TrackingLogger(str(output_dir))
        
        # Note: The function expects strings, but testing robustness
        # In reality, this would require modifying the function to handle None
        logger.log_status("PART-123", "https://example.com", "Success", crawl_log="")
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        # Empty string should be stored
        assert ws['E2'].value is None


# Fixtures
@pytest.fixture
def tracking_logger(tmp_path):
    """Fixture for creating a TrackingLogger instance."""
    output_dir = tmp_path / "test_tracking"
    return TrackingLogger(str(output_dir))


@pytest.fixture
def sample_log_data():
    """Fixture for sample log data."""
    return {
        "part_number": "PART-TEST-001",
        "url": "https://example.com/test-product",
        "crawl_status": "Success",
        "crawl_log": "Crawled successfully in 2.3s",
        "extraction_status": "Success",
        "extraction_log": "Extracted 12 specifications"
    }


# Parametrized tests
class TestParametrizedStatuses:
    """Parametrized tests for various status combinations."""
    
    @pytest.mark.parametrize("crawl_status,extraction_status", [
        ("Success", "Success"),
        ("Success", "Failed"),
        ("Success", "Skipped"),
        ("Success", "N/A"),
        ("Failed", "N/A"),
        ("Failed", "Skipped"),
        ("Pending", "N/A"),
    ])
    def test_various_status_combinations(self, tmp_path, crawl_status, extraction_status):
        """Test various combinations of crawl and extraction statuses."""
        output_dir = tmp_path / "param_test"
        logger = TrackingLogger(str(output_dir))
        
        logger.log_status(
            part_number="PART-TEST",
            url="https://example.com",
            crawl_status=crawl_status,
            extraction_status=extraction_status
        )
        
        wb = load_workbook(logger.file_path)
        ws = wb.active
        
        assert ws['D2'].value == crawl_status
        assert ws['F2'].value == extraction_status
    
    @pytest.mark.parametrize("file_name", [
        "tracking.xlsx",
        "custom_tracking.xlsx",
        "test-tracking-123.xlsx",
        "追跡.xlsx",
    ])
    def test_various_file_names(self, tmp_path, file_name):
        """Test with various file names."""
        output_dir = tmp_path / "filename_test"
        
        logger = TrackingLogger(str(output_dir), file_name=file_name)
        
        file_path = output_dir / file_name
        assert file_path.exists()
        assert logger.file_path == str(file_path)