"""
Data validation utilities.
"""
from bs4 import BeautifulSoup

def validate_required_fields(structured_data: dict) -> tuple[bool, list]:
    """Validates that required fields are present in the structured data.

    Args:
        structured_data: The dictionary of extracted data.

    Returns:
        A tuple containing:
            - bool: True if all required fields are present, False otherwise.
            - list: A list of missing field names if any.
    """
    # Use unified schema - Partnumber key
    partnumber_info = structured_data.get('Partnumber', {})
    required_fields = {
        'part_number': partnumber_info.get('part_number'),
        'category_name_original': structured_data.get('Category', {}).get('category_name_original'),
        'brand_name_original': structured_data.get('Brand', {}).get('brand_name_original')
    }
    missing = [k for k, v in required_fields.items() if not v]
    return len(missing) == 0, missing

def extract_breadcrumb_path_from_html(html_file_path: str) -> list:
    """Extracts the full breadcrumb path from an HTML file.

    Args:
        html_file_path: The path to the cleaned HTML file.

    Returns:
        A list of category names from the breadcrumb (excluding "Home"),
        or an empty list if not found.
    """
    try:
        with open(html_file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        return extract_breadcrumb_path_from_html_content(html_content)
    except Exception as e:
        print(f"⚠️  Could not extract breadcrumb path from HTML file: {e}")
        return []


def extract_breadcrumb_path_from_html_content(html_content: str) -> list:
    """Extracts the full breadcrumb path from HTML content.

    This function returns the breadcrumb path as a list of categories,
    excluding "Home" and other generic categories.

    Args:
        html_content: The raw HTML content as a string.

    Returns:
        A list of category names from the breadcrumb, or an empty list if not found.
    """
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # MISUMI breadcrumb structure: <section><div><ul><li><a>Item</a></li></ul></div></section>
        # The breadcrumb appears as the FIRST semantic section after header
        breadcrumb_container = None
        
        # Strategy 1: Find sections and look for breadcrumb pattern
        # The breadcrumb is typically in a <section> with a <ul> containing breadcrumb links
        for section in soup.find_all('section', limit=5):  # Check first 5 sections only
            uls = section.find_all('ul', recursive=True, limit=1)  # Get first ul in section
            if uls:
                ul = uls[0]
                lis = ul.find_all('li', recursive=False)
                
                # Breadcrumb should have 3-6 items typically
                if 3 <= len(lis) <= 6:
                    # Check if these look like breadcrumb items (mostly have links)
                    link_count = sum(1 for li in lis if li.find('a'))
                    text_count = sum(1 for li in lis if li.get_text(strip=True))
                    
                    # Breadcrumb items should mostly have links or text
                    if link_count + text_count >= len(lis) - 1:
                        breadcrumb_container = ul
                        break
        
        if not breadcrumb_container:
            return []
        
        # Common generic/home category names to skip
        skip_categories = ['home', 'homepage', 'main', 'index', 'all products', 'shop', 'store', 
                          'catalogpage', 'caddownload', 'download', 'catalog', 'pdf', 'misumi home',
                          'misumi']
        
        # Collect all valid categories in order
        breadcrumb_path = []
        
        for li in breadcrumb_container.find_all('li', recursive=False):
            # Get category text - prefer link text, fallback to li text
            link = li.find('a')
            category_text = link.get_text(strip=True) if link else li.get_text(strip=True)
            
            if not category_text:
                continue
            
            # Skip if too short (likely not a real category)
            if len(category_text) < 2:
                continue
            
            # Skip generic category names
            category_lower = category_text.lower()
            if category_lower in skip_categories:
                continue
            
            # Skip if it looks like a product name (contains special characters or numbers at start)
            if category_text and (category_text[0].isdigit() or category_text.startswith('[')):
                continue
            
            # Skip product part numbers (usually uppercase letters with digits, like AN02, KEDSM10)
            # These are typically the product identifier
            if category_text and len(category_text) <= 10:
                # Check if it's mostly uppercase/digits (product number pattern)
                alpha_count = sum(1 for c in category_text if c.isalpha())
                digit_count = sum(1 for c in category_text if c.isdigit())
                if alpha_count > 0 and digit_count > 0 and (alpha_count + digit_count) >= len(category_text) * 0.8:
                    continue
            
            # Skip menu items: long phrases that contain words like "order", "shipping", "status", "history", "faster"
            menu_keywords = ['order', 'shipping', 'status', 'history', 'faster', 'checkout', 'track', 
                            'login', 'register', 'account', 'cart', 'search', 'help', 'about', 'products',
                            'components', 'wiring', 'electrical', 'automation', 'fasteners']  # Add common menu items
            is_menu_item = any(kw in category_lower for kw in menu_keywords)
            if is_menu_item:
                continue
            
            # Avoid duplicates (sometimes breadcrumb has redundant entries)
            if category_text not in breadcrumb_path:
                # Skip if it contains " - " or " / " (these are subcategories within one level)
                if ' - ' not in category_text and ' / ' not in category_text:
                    breadcrumb_path.append(category_text)
        
        # The breadcrumb should typically be 2-4 levels deep
        # If we have more than 5, we probably picked up menu items - trim to first 5
        if len(breadcrumb_path) > 5:
            breadcrumb_path = breadcrumb_path[:5]
        
        return breadcrumb_path
    except Exception as e:
        print(f"⚠️  Could not extract breadcrumb path from HTML content: {e}")
        return []


def trim_breadcrumb_path(breadcrumb_path: list, skip_first: int = 1, max_depth: int = 3) -> list:
    """Trims a breadcrumb path to a limited depth, skipping the first N items.

    Args:
        breadcrumb_path: The full breadcrumb path, e.g., ['Bearings', 'Ball Bearings', 'Deep Groove'].
        skip_first: The number of categories to skip from the beginning. Defaults to 1.
        max_depth: The maximum depth to keep after skipping. Defaults to 3.

    Returns:
        The trimmed breadcrumb path.
    """
    if not breadcrumb_path:
        return []
    
    # Skip the first N items
    trimmed = breadcrumb_path[skip_first:] if len(breadcrumb_path) > skip_first else breadcrumb_path
    
    # Keep only up to max_depth items
    if len(trimmed) > max_depth:
        trimmed = trimmed[:max_depth]
    
    return trimmed
