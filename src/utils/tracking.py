"""
Tracking Module
Handles logging of crawl and extraction status to an Excel tracking sheet.
"""
import os
import datetime
from openpyxl import Workbook, load_workbook
from typing import Optional
import logging

logger = logging.getLogger(__name__)

class TrackingLogger:
    """Logs tracking information to an Excel file."""

    def __init__(self, output_dir: str, file_name: str = "tracking.xlsx"):
        self.output_dir = output_dir
        self.file_path = os.path.join(output_dir, file_name)
        self._ensure_file_exists()

    def _ensure_file_exists(self):
        """Creates the tracking file with headers if it doesn't exist."""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

        if not os.path.exists(self.file_path):
            wb = Workbook()
            ws = wb.active
            ws.title = "Tracking"
            headers = [
                "Timestamp",
                "Part Number",
                "URL",
                "Crawl Status",
                "Crawl Log",
                "Extraction Status",
                "Extraction Log"
            ]
            ws.append(headers)
            wb.save(self.file_path)

    def log_status(
        self,
        part_number: str,
        url: str,
        crawl_status: str,
        crawl_log: str = "",
        extraction_status: str = "N/A",
        extraction_log: str = ""
    ):
        """Updates or appends a status row to the tracking sheet.
        
        If the URL already exists in the tracking sheet, updates that row.
        Otherwise, appends a new row.

        Args:
            part_number: The part number or title of the page.
            url: The URL of the page.
            crawl_status: Status of the crawl (e.g., 'Success', 'Failed').
            crawl_log: Error message or log for the crawl.
            extraction_status: Status of the extraction (e.g., 'Success', 'Failed', 'Skipped').
            extraction_log: Error message or log for the extraction.
        """
        try:
            wb = load_workbook(self.file_path)
            ws = wb.active
            
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Check if URL already exists (search in column C, which is index 3)
            url_found = False
            row_to_update = None
            
            for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=False), start=2):
                # Column C (index 2 in 0-based) contains the URL
                if row[2].value == url:
                    url_found = True
                    row_to_update = row_idx
                    break
            
            if url_found:
                # Update existing row
                ws.cell(row=row_to_update, column=1, value=timestamp)  # Timestamp
                ws.cell(row=row_to_update, column=2, value=part_number)  # Part Number
                ws.cell(row=row_to_update, column=3, value=url)  # URL
                ws.cell(row=row_to_update, column=4, value=crawl_status)  # Crawl Status
                ws.cell(row=row_to_update, column=5, value=crawl_log)  # Crawl Log
                ws.cell(row=row_to_update, column=6, value=extraction_status)  # Extraction Status
                ws.cell(row=row_to_update, column=7, value=extraction_log)  # Extraction Log
            else:
                # Append new row
                row = [
                    timestamp,
                    part_number,
                    url,
                    crawl_status,
                    crawl_log,
                    extraction_status,
                    extraction_log
                ]
                ws.append(row)
            
            wb.save(self.file_path)
            
        except Exception as e:
            logger.error(f"Failed to log tracking data for {part_number}: {e}")
            print(f"❌ Failed to update tracking sheet: {e}")
