"""
Excel Writer Module
Writes extracted structured data to Excel format using openpyxl.
Uses sequential sheet naming (Sheet1, Sheet2, Sheet3).
Image data is expected to be pre-injected into the extracted data by concurrent.py.
"""

import os
from openpyxl import Workbook, load_workbook
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)


def flatten_extracted_data_to_excel(extracted_data_list: List[Dict[str, Any]], output_path: str, 
                                   product_series: str = None, crawled_results_dir: str = "crawled_results"):
    """Appends extracted structured data to an Excel file.

    This function creates the file if it doesn't exist and appends a new row if it does.
    It uses a sequential sheet naming convention (Sheet1, Sheet2, etc.).
    
    Image data is expected to be pre-injected into the extracted data by concurrent.py:
    - For Misumi: Images are extracted from pad_b15 class and injected into data['Image']
    - For NSK: Images are extracted by LLM and stored in data['Image']

    The Excel schema is dynamic, with fixed columns for part number, category,
    brand, and images, followed by a variable number of specification columns.
    
    VALIDATION: Required fields (part_number, category_name_original, brand_name_common,
    brand_name_original) must be non-empty. If any are missing, the row
    is skipped and validation failure info is returned.

    Args:
        extracted_data_list: A list of extracted data dictionaries from the LLM.
        output_path: The path to the Excel file to be created or appended to.
        product_series: The product series name (kept for backward compatibility).
        crawled_results_dir: The base directory for the crawled results (kept for backward compatibility).
    
    Returns:
        dict: {'success': bool, 'validation_failed': bool, 'empty_fields': list}
    """
    
    # Define fixed columns in exact order as per Excel format
    fixed_columns = [
        'part_number',
        'part_number_type',
        'category_name_common',
        'category_name_original',
        'brand_name_common',
        'brand_name_original',
        'subsidiary_cd',
        'partnumber_rules',
        'params',
        'series_name',
        'cad_url',
        'image_alt',
        'image_pass',
        'economy_flag',
        'environment'
    ]
    
    try:
        # Load or create workbook
        if os.path.exists(output_path):
            wb = load_workbook(output_path)
            ws = wb.active
            existing_headers = [cell.value for cell in ws[1]]
        else:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            wb = Workbook()
            ws = wb.active
            # Use sequential sheet naming: Sheet1, Sheet2, Sheet3...
            # The default first sheet is already "Sheet" - we'll rename it to "Sheet1"
            ws.title = f'Sheet{len(wb.sheetnames)}'
            existing_headers = []
        
        # Process each data entry
        for data in extracted_data_list:
            try:
                # Extract base information
                partnumber_info = data.get('Partnumber', {})
                brand_info = data.get('Brand', {})
                category_info = data.get('Category', {})
                specs = data.get('Spec', [])
                
                # VALIDATION: Check required fields before writing to Excel
                # NOTE: series_name is NOT required because NSK website doesn't have series names
                required_fields = {
                    'part_number': partnumber_info.get('part_number', ''),
                    'category_name_original': category_info.get('category_name_original', ''),
                    'brand_name_common': brand_info.get('brand_name_common', ''),
                    'brand_name_original': brand_info.get('brand_name_original', ''),
                }
                
                # Find which required fields are empty
                empty_fields = [field for field, value in required_fields.items() if not value or str(value).strip() == '']
                
                if empty_fields:
                    # Return validation failure info for tracking
                    empty_fields_str = ', '.join(empty_fields)
                    logger.warning(f"⚠️ Skipping row - missing required fields: {empty_fields_str}")
                    print(f"   ⚠️ Skipping row - missing required fields: {empty_fields_str}")
                    # Store validation result in data for tracking
                    data['_validation_failed'] = True
                    data['_empty_fields'] = empty_fields
                    continue  # Skip this row
                
                # Get images from the Image field (pre-injected by concurrent.py)
                # For Misumi: Images extracted from pad_b15 and injected into data['Image']
                # For NSK: Images extracted by LLM and stored in data['Image']
                images_data = data.get('Image', {})
                if images_data.get('image_alt') and images_data.get('image_pass'):
                    image_alt_str = str(images_data['image_alt'])
                    image_pass_str = str(images_data['image_pass'])
                else:
                    # No images found
                    image_alt_str = '[]'
                    image_pass_str = '[]'
                
                # Build row data in exact column order
                # Helper to convert numeric strings to actual numbers
                def to_num(val):
                    if isinstance(val, str):
                        val = val.strip()
                        # Try integer
                        try:
                            return int(val)
                        except ValueError:
                            pass
                        # Try float
                        try:
                            return float(val)
                        except ValueError:
                            pass
                    return val

                row_data = {
                    'part_number': partnumber_info.get('part_number', ''),
                    'part_number_type': partnumber_info.get('part_number_type', ''),
                    'category_name_common': category_info.get('category_name_common', ''),
                    'category_name_original': category_info.get('category_name_original', ''),
                    'brand_name_common': brand_info.get('brand_name_common', ''),
                    'brand_name_original': brand_info.get('brand_name_original', ''),
                    'subsidiary_cd': partnumber_info.get('subsidiary_cd', ''),
                    'partnumber_rules': partnumber_info.get('partnumber_rules', ''),
                    'params': partnumber_info.get('params', ''),
                    'series_name': partnumber_info.get('series_name', ''),
                    'cad_url': partnumber_info.get('cad_url', ''),
                    'image_alt': image_alt_str,  # Array format: ['alt1', 'alt2']
                    'image_pass': image_pass_str,  # Array format: ['url1.jpg', 'url2.gif']
                    'economy_flag': int(partnumber_info.get('economy_flag', 0)) if str(partnumber_info.get('economy_flag', '0')).isdigit() else 0,
                    'environment': partnumber_info.get('environment', ''),
                }
                
                # Add specs dynamically
                for idx, spec in enumerate(specs, start=1):
                    row_data[f'spec_type_{idx}'] = spec.get('spec_type', '')
                    row_data[f'spec_name_original_{idx}'] = spec.get('spec_name_original', '')
                    row_data[f'spec_name_common_{idx}'] = spec.get('spec_name_common', '')
                    # Force numeric conversion for spec values
                    row_data[f'spec_value_{idx}'] = to_num(spec.get('spec_value', ''))
                    row_data[f'spec_unit_{idx}'] = spec.get('spec_unit', '')
                
                # Get all columns (fixed + dynamic specs)
                all_columns = fixed_columns.copy()
                spec_cols = [k for k in row_data.keys() if k.startswith('spec_')]
                # Sort specs: spec_type_1, spec_name_original_1, spec_name_common_1, spec_value_1, spec_unit_1, ...
                spec_cols = sorted(spec_cols, key=lambda x: (
                    int(x.split('_')[-1]),  # Sort by number first
                    ['spec_type', 'spec_name_original', 'spec_name_common', 'spec_value', 'spec_unit'].index('_'.join(x.split('_')[:-1]))
                ))
                all_columns.extend(spec_cols)
                
                # Write header if empty
                if not existing_headers:
                    ws.append(all_columns)
                    existing_headers = all_columns
                else:
                    # Update header with new columns if needed
                    for col in all_columns:
                        if col not in existing_headers:
                            ws.cell(1, len(existing_headers) + 1, col)
                            existing_headers.append(col)
                
                # Prepare row values in correct order
                row_values = [row_data.get(header, '') for header in existing_headers]
                
                # Append row
                ws.append(row_values)
                
            except Exception as e:
                logger.error(f"Error processing data entry: {e}")
                continue
        
        # Save workbook
        wb.save(output_path)
        logger.info(f"✅ Appended to {output_path}")
        
        # Check if any data had validation failures
        validation_failures = [d for d in extracted_data_list if d.get('_validation_failed')]
        if validation_failures:
            empty_fields = validation_failures[0].get('_empty_fields', [])
            return {'success': False, 'validation_failed': True, 'empty_fields': empty_fields}
        
        return {'success': True, 'validation_failed': False, 'empty_fields': []}
        
    except Exception as e:
        logger.error(f"❌ Error saving Excel file: {e}")
        print(f"❌ Error saving Excel file: {e}")
        return {'success': False, 'validation_failed': False, 'empty_fields': [], 'error': str(e)}
