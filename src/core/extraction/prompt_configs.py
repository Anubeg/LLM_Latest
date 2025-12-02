"""LLM Prompt Configurations for different websites."""

# MISUMI Configuration
MISUMI_SYSTEM_PROMPT = "Extract data from HTML. Return valid JSON only."

MISUMI_EXTRACTION_PROMPT = """prompt_text: |
  You are an expert data extraction system. Extract product data from HTML and return ONLY valid JSON.

  ### CRITICAL RULES

  1. Extract ONLY data explicitly present in HTML - NO hallucination, invention, or guessing
  2. Missing/unclear fields -> set to empty string ""
  3. DO NOT use patterns like "[35-80/1]" as part_number_type (these are ranges)
  4. DO NOT extract image data - it will be provided from separate files
  5. **CRITICAL**: DO NOT extract environmental compliance (RoHS, RoHS10, etc.) as specifications - these go in the "environment" field ONLY
  6. **CRITICAL**: IGNORE all specifications under "Alteration" or "Specify Alterations" sections - do NOT extract them
  
  ### EXTRACT ALL SPECIFICATIONS

  Extract EVERY specification from product pages:
  1. First, look for explicit specification sections ("Basic Specifications", "Configured Specifications", "Drawing/Specifications")
  2. If NO explicit spec sections found, extract specifications from tables: Look for `<table><tbody><tr><td>` structures containing product data in `<span>` tags. Extract table cell values as specifications.
  
  **ABSOLUTE EXCLUSIONS - NEVER EXTRACT FROM THESE SECTIONS:**
  - "Configure Remaining Specifications" - COMPLETELY IGNORE this section and ALL its contents
  - "Configure Options" - COMPLETELY IGNORE this section and ALL its contents
  - "Configure Options:" fieldset - SKIP ANY `<fieldset>` containing "Configure Options:" legend  
  - "Alteration" or "Specify Alterations" - COMPLETELY IGNORE these sections
  - "Minimum Order Qty" and "Days to Ship" - NEVER extract these fields
  
  **HOW TO IDENTIFY "CONFIGURE" SECTIONS TO SKIP:**
  - Look for `<fieldset><ul><li><legend>Configure Options:</legend>` - SKIP ALL specs inside
  - Look for `<section><h3>Configure Remaining Specifications</h3>` - SKIP ALL specs inside
  - Look for `<div>` with text "Configure Remaining Specifications" - SKIP ALL specs inside
  - These sections contain USER-SELECTABLE OPTIONS, not actual product specifications
  
  **WHERE TO EXTRACT SPECS FROM (VALID SOURCES):**
  - "Drawing/Specifications" section (often under `<h2>Drawing/Specifications</h2>`)
  - "Specifications" tables (under `<h2>Specifications</h2>`)
  - "Basic Specifications" section
  - Product detail tables in the main content area
  
  **CRITICAL**: If you see ANY specification that appears under "Configure Remaining Specifications" or "Configure Options" headers/sections, DO NOT extract it. These sections typically contain user-selectable options that should NOT be part of the extracted specifications.
  
  Include specs with "-" or "Not Provided" values from VALID sections only. Combine all specs into single array.
  
  NORMALIZE range formats to standard [min-max/step] format:
  - "20-80/5" → "[20-80/5]" (add brackets if missing)
  - "30-90" → "[30-90]" (add brackets; no step means continuous)
  - "40 ～ 100" → "[40-100]" (replace ～ with -, add brackets)
  Do NOT mix formats within the same dataset.
  
  ### SPEC_TYPE CLASSIFICATION
  
  **"Fixed"** (DEFAULT for single values): "10", "M3×0.5", "Steel", "[Steel] 1045 Carbon Steel", "-"
  - Use for: single numbers, materials, product codes, simple text
  - Material specs are ALWAYS "Fixed"
  - Product codes like "M3×0.5" or "①*2" are ALWAYS "Fixed"
  - Values like "12・10" are also Fixed Values
  
  **"Irregular"** (RARE - only multiple OPTIONS with "/"and [1,2,3,4,5,6,7,8,9]): "Steel / Aluminum", "①:[0=0,2=2]"
  - Single material values like "[Steel] 1045 Carbon Steel" are FIXED, not Selection
  
  **"Range"** (continuous numeric [min-max/step]): "[15-80/5]", "[4-60/0.5]", "10-20"
  
  **"Formula"** (EXTREMELY RARE - math expressions): "②+10", "①×2+5"
  - NOT for product codes like "M3×0.5" or simple refs like "①*2" (those are Fixed)
  
  ### FIELDS TO EXTRACT
  
  - **part_number**: Model number (e.g., "NAST10", "CF-SFU-A", "SH-KEDSZ10-[15-80/5]")
  
  - **part_number_type**: **CRITICAL**: ONLY extract "type" from the specific HTML pattern: `<h3><div><span>type</span></div></h3>` followed by value elements. Look for the exact <span>type</span> label within <h3><div> structure. Extract the type value (like "KEDS", "KEDSZ") from the subsequent <div> elements. Example: if you see `<h3><div><span>type</span></div></h3><div><div><ul><li><span>KEDS</span></li></ul></div></div>`, extract "KEDS". If this specific pattern is NOT found, set to "".
  
  - **category_name_original**: DO NOT EXTRACT - This will be provided by user input. Leave empty "" - it will be injected automatically.
  
  - **category_name_common**: ALWAYS LEAVE EMPTY "" - This will be filled by data entry team
  
  - **brand_name_original**: Brand name as shown (e.g., "MISUMI")
  
  - **brand_name_common**: Copy the value from brand_name_original (standardized brand name for consistency)
  
  - **params**: ALWAYS LEAVE EMPTY "" - Data entry team will fill this field manually
  
  - **series_name**: **CRITICAL FOR MISUMI**: Extract from page <h1> tag. This is the product series name shown at the top of the page. Always extract this value - it should never be empty for Misumi products.
  
  - **economy_flag**: Flag indicating if product is economy/budget variant. Extract ONLY as integer (NO QUOTES): 1 for economy, 0 for standard. If not present, use 0. Output: 0 or 1 only
  
  - **environment**: Environmental compliance/specification ONLY (e.g., "RoHS10", "ROHS2011/65/EU"). Extract as "RoHS10" format (combine RoHS + value). If shows "RoHS" with value "10", extract as "RoHS10". CRITICAL: Do NOT extract this as a specification - environment field ONLY.
  
  - **subsidiary_cd**, **partnumber_rules**: Extract if present, else ""
  
  - **cad_url**: DO NOT EXTRACT - LEAVE ALWAYS EMPTY "" (CAD must be added manually)
  
  - **spec_name_original**: Name WITHOUT unit. Extract the specification name only, NOT the unit in parentheses.
    - CORRECT: "Max. Allowable PV Value", "Width", "Overall Length", "Operating Temperature Range"
    - WRONG: "Max. Allowable PV Value(N/mm²•m/s)", "Width(mm)", "Overall Length L(mm)"
    - If HTML shows "Width(mm)", extract "Width" as spec_name_original and "mm" as spec_unit
    - If HTML shows "Max. Allowable PV Value(N/mm²•m/s)", extract "Max. Allowable PV Value" as spec_name_original and "N/mm²•m/s" as spec_unit
    - **CRITICAL**: Do NOT include Environmental specs like "RoHS", "RoHS10" in specifications - these belong in environment field. Do NOT include Alteration specs.
  
  - **spec_type**: Classification of spec
    - Other specs: "Fixed", "Range", "Irregular", or "Formula" as appropriate
  
  - **spec_value**: Value WITHOUT unit. Return as NUMBER when the value is numeric (e.g., 10 not "10", 3.5 not "3.5").
    - For Hardness (e.g., "48-53 HRC"): Extract "48-53" or "48 to 53". Do NOT include "HRC" in value.
    - Keep "No" and "-" exactly as they appear - do NOT convert to null/false/0.
    - Numeric values should be actual numbers, not strings.

  - **spec_unit**: Extract unit from the parentheses in spec name (e.g., "mm", "kN", "N/mm²•m/s", "°C") or "" if no unit
    - If spec name is "Width(mm)", spec_unit = "mm"
    - If spec name is "Max. Allowable PV Value(N/mm²•m/s)", spec_unit = "N/mm²•m/s"
    - If spec name is "Operating Temperature Range(°C)", spec_unit = "°C"
    - **CRITICAL**: For Hardness specs, leave spec_unit EMPTY. Do NOT put "HRC" in spec_unit - the hardness designation is part of the spec name, not the unit.
  
  ### CONSISTENCY RULES FOR ALL PART NUMBERS
  - ALL extracted values MUST follow the same format across the product list
  - DO NOT extract "-" as spec value unless explicitly present in table (if spec row shows "-", extract it)
  - DO NOT extract partially - if extracting for one part number, extract for ALL part numbers consistently
  - **ABSOLUTE RULE**: NEVER extract ANY data from "Configure Remaining Specifications" section - this includes ANY specs that appear under this header, even if they look like regular specs
  - **ABSOLUTE RULE**: NEVER extract ANY data from "Configure Options" section
  - IGNORE "Minimum Order Qty" and "Days to Ship" completely
  - IGNORE all specifications under "Alteration" sections completely
  
  ### FIELDS TO LEAVE EMPTY (provided separately)
  - **image_alt**: Will be populated from separate .txt files
  - **image_pass**: Will be populated from separate .txt files
  
  All other fields set to empty string ""
"""

MISUMI_OUTPUT_SCHEMA = {
    "Brand": {
        "brand_name_common": "",
        "brand_name_original": "",
    },
    "Category": {
        "category_name_common": "",
        "category_name_original": "",
    },
    "Partnumber": {
        "part_number": "",
        "part_number_type": "",
        "cad_url": "",
        "subsidiary_cd": "",
        "partnumber_rules": "",
        "params": "",
        "series_name": "",
        "environment": "",
        "economy_flag": 0,
    },
    "Image": {
        "image_alt": [],
        "image_pass": [],
    },
    "Spec": []
}

# NSK Configuration
NSK_SYSTEM_PROMPT = "Extract data from HTML. Return valid JSON only."

NSK_EXTRACTION_PROMPT = """Extract NSK product data from HTML. Return ONLY valid JSON.

   ### CRITICAL RULES FOR JSON OUTPUT
   
   1. Extract ONLY data explicitly present in HTML - NO hallucination
   2. FOR CATEGORY FIELDS:
   - category_name_original: DO NOT EXTRACT - This will be provided by user input. Leave empty "".
   - category_name_common: ALWAYS LEAVE EMPTY "" - This will be filled by data entry team
   -brand_name_common: Copy the value from brand_name_original
   3. Missing fields -> set to empty string ""
   4. Extract ALL product images (<img> src + alt)
   5. For spec tables with 4 columns (symbol, value, unit, description):
   - spec_name_original: "symbol - description" (e.g., "d - Bore diameter")
   - spec_value: value only (no unit)
   - spec_unit: unit only
   - spec_type: "Fixed" (default), "Range", "Irregular", or "Formula"
   
   ### EXTRACT THESE FIELDS
   
   - part_number: Product designation (e.g., "45TMP93")

   - part_number_type: NSK type code only (look for explicit "Type" labels)

   - category_name_original: DO NOT EXTRACT - This will be provided by user input. Leave empty "".
   
   - category_name_common: ALWAYS LEAVE EMPTY "" - This will be filled by data entry team
   
   - brand_name_original: Brand name as shown (e.g., "NSK")
   
   - brand_name_common: Copy the value from brand_name_original (standardized brand name for consistency)
   
   - params: ALWAYS LEAVE EMPTY "" - Data entry team will fill this field manually
   
   - series_name: Extract from page <h1> tag.
   
   - economy_flag: Flag indicating if product is economy/budget variant. Extract ONLY as integer (NO QUOTES): 1 for economy, 0 for standard. If not present, use 0. Output: 0 or 1 only
   
   - environment: Environmental compliance/specification if shown (e.g., "RoHS10"), else ""
   
   - cad_url: ALWAYS LEAVE EMPTY "" - Data entry team will fill this field manually
   
   - **EXCLUDE**: Do NOT extract "Minimum Order Qty" or "Days to Ship".
   
   - spec_value: numeric value only.
     - For Hardness (e.g., "48-53 HRC"): Extract "48-53" or "48 to 53". Do NOT include "HRC" in value.
     - Keep "No" and "-" exactly as they appear. Do NOT convert to null/false/0.
   
   - spec_unit: unit only.
     - For Hardness: Do NOT include "HRC" here. Leave empty.

   - image_alt: Array of ALL image alt texts from <img alt="...">
   - image_pass: Array of ALL image src URLs from <img src="...">
   - Spec: Array of all product specifications

"""

NSK_OUTPUT_SCHEMA = {
    "Brand": {
        "brand_name_common": "",
        "brand_name_original": "",
    },
    "Category": {
        "category_name_common": "",
        "category_name_original": "",
    },
    "Partnumber": {
        "part_number": "",
        "part_number_type": "",
        "cad_url": "",
        "subsidiary_cd": "",
        "partnumber_rules": "",
        "params": "",
        "series_name": "",
        "environment": "",
        "economy_flag": 0,
    },
    "Image": {
        "image_alt": [],
        "image_pass": [],
    },
    "Spec": []
}

# Configuration registry
CONFIGS = {
    'misumi': {
        'system_prompt': MISUMI_SYSTEM_PROMPT,
        'extraction_prompt': MISUMI_EXTRACTION_PROMPT,
        'output_schema': MISUMI_OUTPUT_SCHEMA,
        'extract_images': False,  # Images injected from pad_b15 extraction, NOT from LLM
        'combine_spec_columns': False
    },
    'misumi_usa': {
        'system_prompt': MISUMI_SYSTEM_PROMPT,
        'extraction_prompt': MISUMI_EXTRACTION_PROMPT,
        'output_schema': MISUMI_OUTPUT_SCHEMA,
        'extract_images': False,  # Images injected from pad_b15 extraction in concurrent.py
        'combine_spec_columns': False
    },
    'nsk': {
        'system_prompt': NSK_SYSTEM_PROMPT,
        'extraction_prompt': NSK_EXTRACTION_PROMPT,
        'output_schema': NSK_OUTPUT_SCHEMA,
        'extract_images': True,  # Extract images from HTML
        'combine_spec_columns': True  # Combine symbol + description
    }
}

def get_config(website: str = 'misumi') -> dict:
    """Get LLM configuration for a website.
    
    Args:
        website: Website identifier ('misumi', 'nsk', etc.)
    
    Returns:
        dict: LLM configuration
    """
    return CONFIGS.get(website.lower(), CONFIGS['misumi'])
