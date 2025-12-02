"""
Data Transformer Module
Shared logic for flattening nested product data into tabular format.
Used by both Excel Writer and Frontend Display.
"""

from typing import Dict, Any, List
import logging
import os

logger = logging.getLogger(__name__)

def flatten_product_data(data: Dict[str, Any], image_data_from_txt: Dict = None) -> Dict[str, Any]:
    """Flattens a single product data dictionary into a flat structure.
    
    Args:
        data: The raw nested dictionary from LLM extraction.
        image_data_from_txt: Optional dictionary containing image data from .txt file.
        
    Returns:
        A flat dictionary with keys corresponding to Excel columns.
    """
    try:
        # Extract base information
        partnumber_info = data.get('Partnumber', {})
        brand_info = data.get('Brand', {})
        category_info = data.get('Category', {})
        specs = data.get('Spec', [])
        # Get images from unified schema
        images_from_llm = data.get('Image', {})
        
        # Determine image source
        image_alt_str = '[]'
        image_pass_str = '[]'
        
        if images_from_llm.get('image_alt') and images_from_llm.get('image_pass'):
            # Use images extracted by LLM
            image_alt_str = str(images_from_llm['image_alt'])
            image_pass_str = str(images_from_llm['image_pass'])
        elif image_data_from_txt and image_data_from_txt.get('image_alt'):
            # Use images from .txt file
            image_alt_str = str(image_data_from_txt['image_alt'])
            image_pass_str = str(image_data_from_txt['image_pass'])
        
        # Build row data
        row_data = {
            'part_number': partnumber_info.get('part_number', ''),
            'part_number_type': partnumber_info.get('part_number_type', ''),
            'category_name_original': category_info.get('category_name_original', ''),
            'category_name_common': category_info.get('category_name_common', ''),
            'brand_name_original': brand_info.get('brand_name_original', ''),
            'brand_name_common': brand_info.get('brand_name_common', ''),
            'subsidiary_cd': partnumber_info.get('subsidiary_cd', ''),
            'partnumber_rules': partnumber_info.get('partnumber_rules', ''),
            'series_name': partnumber_info.get('series_name', ''),
            'cad_url': partnumber_info.get('cad_url', ''),
            'image_alt': image_alt_str,
            'image_pass': image_pass_str,
        }
        
        # Add specs dynamically
        for idx, spec in enumerate(specs, start=1):
            row_data[f'spec_type_{idx}'] = spec.get('spec_type', '')
            row_data[f'spec_name_original_{idx}'] = spec.get('spec_name_original', '')
            row_data[f'spec_name_common_{idx}'] = spec.get('spec_name_common', '')
            row_data[f'params_{idx}'] = spec.get('params', '')
            row_data[f'spec_value_{idx}'] = spec.get('spec_value', '')
            row_data[f'spec_unit_{idx}'] = spec.get('spec_unit', '')
            
        return row_data
    except Exception as e:
        logger.error(f"Error flattening product data: {e}")
        return {}

def transform_list_to_flat_data(extracted_data_list: List[Dict[str, Any]], crawled_results_dir: str = "/app/data/results") -> List[Dict[str, Any]]:
    """Transforms a list of extracted data into a flat list of dicts.
    
    Handles loading image data from .txt files if needed.
    """
    flat_list = []
    
    # Cache image data per product series to avoid repeated file reads
    image_cache = {}
    
    # Try to import image reader
    try:
        from src.utils.image_reader import find_txt_file_for_product, read_image_data_from_txt
        has_image_reader = True
    except ImportError:
        has_image_reader = False
        find_txt_file_for_product = lambda *args: None
        read_image_data_from_txt = lambda *args: {}

    for data in extracted_data_list:
        product_series = data.get('_product') # Added in concurrent.py
        
        image_data = None
        if product_series and has_image_reader:
            if product_series not in image_cache:
                txt_file = find_txt_file_for_product(product_series, crawled_results_dir)
                if txt_file:
                    image_cache[product_series] = read_image_data_from_txt(txt_file)
                else:
                    image_cache[product_series] = {'image_alt': [], 'image_pass': []}
            image_data = image_cache[product_series]
            
        flat_data = flatten_product_data(data, image_data)
        if flat_data:
            flat_list.append(flat_data)
            
    return flat_list
