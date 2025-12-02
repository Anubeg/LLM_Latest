"""
Image Reader Module
Reads image metadata from .txt files in crawled_results directories.
"""

import os
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


def find_txt_file_for_product(product_series: str, crawled_results_dir: str = "crawled_results") -> str:
    """Finds the .txt file for a given product series in the crawled results.

    Args:
        product_series: The name of the product series (e.g., "Loose Slot Tenons - DIN 6323").
        crawled_results_dir: The base directory where crawled results are stored.

    Returns:
        The path to the .txt file, or None if it is not found.
    """
    # Search in all subdirectories of crawled_results
    for root, dirs, files in os.walk(crawled_results_dir):
        for file in files:
            if file.endswith('.txt') and product_series in file:
                txt_path = os.path.join(root, file)
                logger.info(f"📄 Found .txt file: {txt_path}")
                return txt_path
    
    # Only warn for MISUMI products (NSK extracts images from HTML directly, no .txt files needed)
    if "misumi" in crawled_results_dir.lower():
        logger.warning(f"⚠️  No .txt file found for product: {product_series}")
    return None


def read_image_data_from_txt(txt_file_path: str) -> Dict[str, List[str]]:
    """Reads image metadata from a .txt file and returns it as a dictionary.

    The .txt file is expected to be in a specific format, with image source
    and alt text separated by "---".

    Args:
        txt_file_path: The path to the .txt file.

    Returns:
        A dictionary containing two keys: 'image_alt' and 'image_pass',
        each with a list of the corresponding strings.
    """
    image_alts = []
    image_passes = []
    
    try:
        with open(txt_file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Split by separator "---"
        image_blocks = content.split('---')
        
        for block in image_blocks:
            block = block.strip()
            if not block:
                continue
            
            # Extract Image SRC and Image ALT
            src_line = None
            alt_line = None
            
            for line in block.split('\n'):
                line = line.strip()
                if line.startswith('Image SRC:'):
                    src_line = line.replace('Image SRC:', '').strip()
                elif line.startswith('Image ALT:'):
                    alt_line = line.replace('Image ALT:', '').strip()
            
            # Only add if both SRC and ALT are found
            if src_line and alt_line:
                # Filter out UI icons and system images
                if not any(skip in src_line for skip in [
                    '/system/_next/static/media/',
                    'heart', 'catalog-page', 'cad-download'
                ]):
                    image_passes.append(src_line)
                    image_alts.append(alt_line)
        
        logger.info(f"📸 Extracted {len(image_alts)} images from {os.path.basename(txt_file_path)}")
        
    except Exception as e:
        logger.error(f"❌ Error reading .txt file {txt_file_path}: {e}")
    
    return {
        'image_alt': image_alts,
        'image_pass': image_passes
    }
