"""
Extraction pipeline - handles the main extraction workflow.
"""
import os
import logging
from src.core.extraction.extractor import extract_structured_data
from src.utils.excel_writer import flatten_extracted_data_to_excel
from .file_handlers import (
    find_data_files, 
    clean_filename, 
    save_json_backup, 
    log_extraction_result,
    is_already_extracted
)
from .validators import validate_required_fields, extract_breadcrumb_path_from_html, trim_breadcrumb_path


def process_single_file(file_path: str, extracted_data_dir: str, excel_output_dir: str, 
                       user_provided_category: str = None) -> tuple[bool, str, str]:
    """Processes a single HTML file through the extraction pipeline.

    This involves reading the file, extracting the breadcrumb path, checking for 404
    or homepage content, extracting structured data using an LLM, validating the
    data, and saving the results to JSON and Excel.

    Args:
        file_path: Path to the HTML file.
        extracted_data_dir: Directory for JSON backups.
        excel_output_dir: Directory for Excel outputs.
        user_provided_category: An optional category name provided by the user.

    Returns:
        A tuple containing:
            - bool: True if processing was successful, False otherwise.
            - str: An error message if processing failed, otherwise an empty string.
            - str: The parent category determined for the file.
    """
    filename = os.path.basename(file_path)
    logger = logging.getLogger(__name__)

    parent_dir = os.path.dirname(file_path)
    grandparent_dir = os.path.dirname(parent_dir)
    
    # Check if we're in a cleaned_html subfolder (MISUMI structure)
    if os.path.basename(parent_dir) == 'cleaned_html':
        # MISUMI: Go up 2 levels to get product folder
        product_series = os.path.basename(grandparent_dir)
    else:
        # NSK or other: Use filename as product series (without _cleaned.html suffix)
        product_series = filename.replace('_cleaned.html', '').replace('.html', '')
    
    # Use user-provided category if available, otherwise try to extract from HTML
    breadcrumb_path = []  # Will store full breadcrumb path like ['Bearing Accessories', 'Nut']
    parent_category = None
    
    if user_provided_category:
        parent_category = user_provided_category
        breadcrumb_path = [user_provided_category]
        print(f"📁 Using user-provided category: {parent_category}")
    else:
        # Try to extract full breadcrumb path from HTML
        try:
            breadcrumb_path = extract_breadcrumb_path_from_html(file_path)
            
            # If breadcrumb extraction fails (homepage/404 files), 
            # EXHAUSTIVELY search ALL sibling HTML files in the product_series folder
            if not breadcrumb_path:
                product_series_dir = os.path.dirname(file_path)
                all_html_files = [f for f in os.listdir(product_series_dir) if f.endswith('.html')]
                
                # Try all files (this ensures we find at least one valid breadcrumb)
                for other_file in all_html_files:
                    if other_file == filename:
                        continue
                    other_file_path = os.path.join(product_series_dir, other_file)
                    try:
                        breadcrumb_path = extract_breadcrumb_path_from_html(other_file_path)
                        if breadcrumb_path:
                            print(f"📁 Breadcrumb path {breadcrumb_path} determined from {other_file}")
                            break
                    except Exception:
                        # Skip problematic files and continue searching
                        continue
            
            # Get parent category (last item in breadcrumb path)
            parent_category = breadcrumb_path[-1] if breadcrumb_path else "Uncategorized"

            if not breadcrumb_path:
                breadcrumb_path = ["Uncategorized"]
                parent_category = "Uncategorized"
                print(f"⚠️  Could not determine breadcrumb path from HTML, using temporary 'Uncategorized'")
        except Exception as e:
            logger.warning(f"Error extracting breadcrumb path: {e}")
            breadcrumb_path = ["Uncategorized"]
            parent_category = "Uncategorized"
    
    breadcrumb_path = trim_breadcrumb_path(breadcrumb_path, skip_first=1, max_depth=3)
    
    # Create breadcrumb folder path: e.g., "Ball_Bearings/Deep_Groove_Ball_Bearings/Single-Row_Deep_Groove_Ball_Bearings"
    breadcrumb_folder_path = os.path.join(*[clean_filename(cat) for cat in breadcrumb_path])
    
    # IMPORTANT: Log file is ALWAYS at breadcrumb path level
    # Each product_series gets its own sheet within that log file
    category_log_file = os.path.join(excel_output_dir, breadcrumb_folder_path, "extraction_log.xlsx")
    
    # Check if already extracted
    if is_already_extracted(category_log_file, filename):
        print(f"⏭️  Skipping: Already extracted (found in log)")
        return True, "", parent_category
    
    # Read file
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            raw_content = f.read()
        print(f"📏 Content length: {len(raw_content)} characters")
    except Exception as e:
        error_msg = f"Error reading file: {e}"
        print(f"❌ {error_msg}")
        return False, error_msg, parent_category

    # Check if this is a non-product page (homepage or 404)
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw_content, 'html.parser')
    title = soup.find('title')
    title_text = title.get_text() if title else ""
    
    # Detect 404 error pages
    if "PAGE NOT FOUND" in title_text or "404" in title_text:
        error_msg = "404 error page (product not found)"
        print(f"❌ {error_msg}")
        log_extraction_result(category_log_file, product_series, filename, "Failed", "", 0, error_msg)
        return False, error_msg, parent_category
    
    # Detect generic homepage HTML (configurable for different sites)
    # Check for generic titles or missing product-specific content
    is_homepage = False
    homepage_indicators = [
        "Configurable Components",
        "Industrial Components Supply",
        "Distributor & Manufacturer",
        "Welcome to",
        "Home Page"
    ]
    if any(indicator in title_text for indicator in homepage_indicators):
        # Additional check: does page have product specifications?
        spec_indicators = soup.find_all(['table', 'div'], class_=lambda x: x and ('spec' in x.lower() or 'product' in x.lower()))
        if not spec_indicators:
            is_homepage = True
    
    if is_homepage:
        error_msg = "Homepage HTML (generic homepage, not a product page)"
        print(f"❌ {error_msg}")
        log_extraction_result(category_log_file, product_series, filename, "Failed", "", 0, error_msg)
        return False, error_msg, parent_category

    # Extract with LLM, passing parent_category for auto-fill
    try:
        # Detect website type from HTML content or URL patterns
        website_type = 'misumi'  # Default
        if 'oss.nsk.com' in raw_content or 'NSK' in raw_content or 'nsk' in filename.lower():
            website_type = 'nsk'
            print("🌐 Detected NSK website - using NSK extraction config")
        elif 'misumi' in raw_content.lower() or 'misumi' in filename.lower():
            website_type = 'misumi'
            print("🌐 Detected MISUMI website - using MISUMI extraction config")
        
        print("🔄 Extracting structured data with LLM...")
        structured_data = extract_structured_data(raw_content, category_name=parent_category, website=website_type)
        
        if not structured_data:
            error_msg = "Failed to extract data - empty result"
            print(f"❌ {error_msg}")
            log_extraction_result(category_log_file, product_series, filename, "Failed", "", 0, error_msg)
            return False, error_msg, parent_category
        
        # Validate required fields
        is_valid, missing = validate_required_fields(structured_data)
        if not is_valid:
            error_msg = f"Missing required fields: {missing}"
            print(f"❌ {error_msg}")
            log_extraction_result(category_log_file, product_series, filename, "Failed", "", 0, error_msg)
            return False, error_msg, parent_category
        
        # Extract info for logging (use unified schema)
        partnumber_info = structured_data.get('Partnumber', {})
        part_number = partnumber_info.get('part_number', '')
        # Use unified schema - Spec key
        specs_list = structured_data.get('Spec', [])
        specs_count = len(specs_list)
        
        print(f"✅ Extracted {specs_count} specifications")
        print(f"📁 Parent Category: {parent_category}")
        
        # Save JSON backup
        if save_json_backup(structured_data, breadcrumb_folder_path, product_series, extracted_data_dir):
            print(f"💾 JSON: {breadcrumb_folder_path}/{clean_filename(product_series)}.json")
        
        # Save to Excel with product_series for image lookup
        excel_path = os.path.join(excel_output_dir, breadcrumb_folder_path, 
                                  f"{clean_filename(product_series)}.xlsx")
        os.makedirs(os.path.dirname(excel_path), exist_ok=True)
        
        # Use the updated category_log_file path and pass product_series for image data
        if flatten_extracted_data_to_excel([structured_data], excel_path, product_series=product_series):
            print(f"📊 Excel: {breadcrumb_folder_path}/{clean_filename(product_series)}.xlsx")
            log_extraction_result(category_log_file, product_series, filename, "Success", part_number, specs_count)
            return True, "", parent_category
        else:
            error_msg = "Error saving to Excel"
            print(f"❌ {error_msg}")
            log_extraction_result(category_log_file, product_series, filename, "Failed", part_number, specs_count, error_msg)
            return False, error_msg, parent_category
            
    except Exception as e:
        logger.exception("Error extracting structured data.")
        error_msg = f"Exception: {str(e)}"
        print(f"❌ Error: {e}")
        # Log exception error
        log_extraction_result(category_log_file, product_series, filename, "Failed", "", 0, error_msg)
        return False, error_msg, parent_category



def run_extraction_pipeline(crawled_results_dir: str, extracted_data_dir: str, 
                           excel_output_dir: str, limit: int = None, auto_yes: bool = False):
    """Runs the complete extraction pipeline on a directory of crawled HTML files.

    This function finds all HTML files, asks the user for a category if needed,
    and then processes each file through the `process_single_file` function,
    handling limits and user confirmations.

    Args:
        crawled_results_dir: Directory containing the crawled HTML files.
        extracted_data_dir: Directory where JSON backups will be stored.
        excel_output_dir: Directory where the final Excel files will be saved.
        limit: An optional maximum number of files to process.
        auto_yes: If True, skips all user confirmation prompts.
    """
    logger = logging.getLogger(__name__)
    
    print("=" * 60)
    print("Data Extraction & Excel Saving Pipeline")
    print("=" * 60)
    
    # Ask user for category_name_original
    user_category = None
    print("\n📁 Category Name Configuration")
    print("-" * 60)
    
    # Get folder name from crawled_results_dir structure
    # Example: C:\Users\PRASIDDHA\Downloads\Misumi-Web-Crawler\crawled_results\Machine Keys
    try:
        # Find first subdirectory in crawled_results (category folder)
        category_folders = [d for d in os.listdir(crawled_results_dir) 
                          if os.path.isdir(os.path.join(crawled_results_dir, d))]
        
        if category_folders:
            suggested_category = category_folders[0]  # Use first category as example
            print(f"Found category folder: {suggested_category}")
            print(f"\nExample: {crawled_results_dir}\\{suggested_category}")
    except Exception:
        suggested_category = "Machine Keys"
    
    print(f"\n💡 Tip: Press Enter to auto-detect from breadcrumb HTML")
    print(f"   Or provide category name (e.g., '{suggested_category}')")
    
    response = input("\nEnter category_name_original (or press Enter to auto-detect): ").strip()
    
    if response:
        user_category = response
        print(f"✅ Using category: {user_category}")
    else:
        print("✅ Will auto-detect category from HTML breadcrumb")
    
    print("=" * 60)

    # Find input files
    try:
        html_files = find_data_files(crawled_results_dir, "cleaned_html")
        if not html_files:
            print(f"\n❌ No HTML files found in {crawled_results_dir}")
            return
        print(f"\n✅ Found {len(html_files)} HTML files to process")
    except Exception as e:
        print(f"\n❌ Error finding data files: {e}")
        return

    # Limit number of files if specified
    if limit is not None:
        html_files = html_files[:limit]
        print(f"✅ Processing first {limit} files")
    elif not auto_yes and len(html_files) > 5:
        print(f"\n⚠️  Processing {len(html_files)} files will take time and use OpenAI API credits")
        try:
            response = input(f"Process all {len(html_files)} files? (y/n) or enter number to process: ").strip().lower()
            if response == 'n':
                print("❌ Cancelled by user")
                return
            elif response.isdigit():
                limit = int(response)
                html_files = html_files[:limit]
                print(f"✅ Processing first {limit} files")
        except (KeyboardInterrupt, EOFError):
            print("\n❌ Cancelled by user")
            return

    # Process each file
    total_success = 0
    total_failed = 0
    categories_processed = set()

    for idx, file_path in enumerate(html_files, 1):
        filename = os.path.basename(file_path)
        
        # Skip Root.html files (temporary crawl results)
        if filename.lower() == 'root.html':
            print(f"\n⏭️  Skipping {filename} (temporary file)")
            continue
            
        print(f"\n{'='*60}\nProcessing file {idx}/{len(html_files)}: {filename}\n{'='*60}")
        
        success, _, parent_category = process_single_file(file_path, extracted_data_dir, excel_output_dir, user_category)
        if success:
            total_success += 1
            if parent_category:
                categories_processed.add(parent_category)
        else:
            total_failed += 1

    # Summary
    print(f"\n{'='*60}\n📊 Processing Complete!\n{'='*60}")
    print(f"✅ Successful: {total_success}\n❌ Failed: {total_failed}\n📁 Total files: {len(html_files)}")
    if categories_processed:
        print(f"\n📋 Extraction logs saved in category folders:")
        for cat in sorted(categories_processed):
            log_path = os.path.join(excel_output_dir, clean_filename(cat), "extraction_log.xlsx")
            print(f"   - {log_path}")

