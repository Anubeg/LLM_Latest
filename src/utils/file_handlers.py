"""
File handling utilities - reading, saving, and organizing files.
"""
import os
import json
import logging
from openpyxl import Workbook, load_workbook
from datetime import datetime


def find_data_files(crawled_results_dir: str, cleaned_html_dir: str) -> list:
    """Finds all cleaned HTML files in the crawled results directory.

    This function supports two folder structures:
    1. MISUMI-style: crawled_results/category/product/cleaned_html/*.html
    2. NSK-style: crawled_results/category/*.html (files directly in the category folder)

    Args:
        crawled_results_dir: The base directory where crawled results are stored.
        cleaned_html_dir: The name of the subfolder containing cleaned HTML files (e.g., "cleaned_html").

    Returns:
        A list of paths to all the HTML files found.
    """
    html_files = []
    
    # Walk through all subdirectories
    for root, dirs, files in os.walk(crawled_results_dir):
        for file in files:
            if file.endswith(".html"):
                # Check if file is in cleaned_html subfolder (MISUMI structure)
                if cleaned_html_dir in root:
                    html_files.append(os.path.join(root, file))
                # Or if file is directly in category folder (NSK/other structure)
                elif root != crawled_results_dir:  # Not in base crawled_results dir
                    # Check if this is a category folder (direct child of crawled_results)
                    rel_path = os.path.relpath(root, crawled_results_dir)
                    # If it's a single-level folder (no subdirectories), it's a category folder
                    if os.sep not in rel_path or rel_path.count(os.sep) == 0:
                        html_files.append(os.path.join(root, file))
    
    return html_files


def clean_filename(name: str) -> str:
    """Removes invalid characters from a string to make it a valid filename.

    This function is designed to work with filenames that may contain
    Japanese or other special characters.

    Args:
        name: The filename to clean.

    Returns:
        The cleaned filename.
    """
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, '_')
    return name.strip()


def save_json_backup(data: dict, parent_category: str, product_series: str, base_dir: str) -> bool:
    """Saves extracted data to a JSON backup file in append mode.

    If the JSON file already exists, the new data will be appended to the
    list of items in the file.

    Args:
        data: The extracted data dictionary to save.
        parent_category: The parent category folder name or a breadcrumb path
            (e.g., "category1/category2").
        product_series: The product series name, used as the filename.
        base_dir: The base directory where JSON files are stored.

    Returns:
        True if the file was saved successfully, False otherwise.
    """
    try:
        # Parent category might be a breadcrumb path (e.g., "Bearing_Accessories/Nut")
        # If it contains "/" it's already been cleaned, otherwise clean it
        if "/" in parent_category or "\\" in parent_category:
            # Already a breadcrumb path with separators, don't clean it further
            json_dir = os.path.join(base_dir, parent_category)
        else:
            # Single category name, clean it
            json_dir = os.path.join(base_dir, clean_filename(parent_category))
        
        os.makedirs(json_dir, exist_ok=True)
        json_path = os.path.join(json_dir, f"{clean_filename(product_series)}.json")
        
        # Load existing or create new list
        if os.path.exists(json_path):
            with open(json_path, 'r', encoding='utf-8') as f:
                try:
                    json_list = json.load(f)
                    if not isinstance(json_list, list):
                        json_list = [json_list]
                except json.JSONDecodeError:
                    json_list = []
        else:
            json_list = []
        
        # Append and save
        json_list.append(data)
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_list, f, ensure_ascii=False, indent=2)
        
        return True
    except Exception as e:
        logging.getLogger(__name__).error(f"Error saving JSON backup: {e}")
        return False


def log_extraction_result(log_file: str, product_series: str, filename: str, status: str, 
                          part_number: str = "", specs_count: int = 0, error_msg: str = ""):
    """Logs the result of an extraction to an Excel file.

    Each product series gets its own sheet within the log file for a given category.

    Args:
        log_file: The path to the Excel log file (one per category).
        product_series: The product series name, which is used as the sheet name.
        filename: The name of the HTML file that was processed.
        status: The status of the extraction ("Success" or "Failed").
        part_number: The extracted part number, if successful.
        specs_count: The number of specifications extracted, if successful.
        error_msg: The error message, if the extraction failed.
    """
    try:
        # Load or create workbook
        if os.path.exists(log_file):
            wb = load_workbook(log_file)
        else:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            wb = Workbook()
            # Remove default sheet if it exists
            if 'Sheet' in wb.sheetnames:
                wb.remove(wb['Sheet'])
        
        # Use full product_series name as sheet name
        sheet_name = product_series
        
        # Clean sheet name: remove invalid Excel sheet name characters
        # Invalid chars: \ / ? * [ ]
        invalid_chars = r'[\\/\?*\[\]]'
        import re
        sheet_name = re.sub(invalid_chars, '_', sheet_name)
        
        # Note: Excel has a 31-character limit for sheet names, but openpyxl allows longer names
        # The sheet name will be preserved as-is for readability
        
        if sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
        else:
            ws = wb.create_sheet(title=sheet_name)
            # Add header row for new sheet
            ws.append(['Timestamp', 'Filename', 'Status', 'Part Number', 'Specs Count', 'Error Message'])
        
        # Append log entry
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ws.append([timestamp, filename, status, part_number, specs_count, error_msg])
        
        # Save
        wb.save(log_file)
    except Exception as e:
        logging.getLogger(__name__).error(f"Error logging extraction result: {e}")


def is_already_extracted(log_file: str, filename: str) -> bool:
    """Checks if a file has already been successfully extracted by checking the log.

    Args:
        log_file: The path to the extraction log file.
        filename: The name of the HTML file to check.

    Returns:
        True if the file was already successfully extracted, False otherwise.
    """
    try:
        if not os.path.exists(log_file):
            return False
        
        wb = load_workbook(log_file)
        
        # Check all sheets in the log for this filename with Success status
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for row in ws.iter_rows(min_row=2, values_only=True):  # Skip header
                if row and len(row) >= 3:
                    log_filename = row[1]  # Filename is in column 2
                    status = row[2]        # Status is in column 3
                    
                    if log_filename == filename and status == "Success":
                        return True
        
        return False
    except Exception as e:
        logging.getLogger(__name__).error(f"Error checking extraction log: {e}")
        return False
