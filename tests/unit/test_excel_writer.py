import os
import sys
import pytest
from openpyxl import load_workbook
from unittest.mock import MagicMock, patch

# Import the function to be tested
from src.utils.excel_writer import flatten_extracted_data_to_excel

# --- Fixtures ---

@pytest.fixture
def sample_data():
    """Provides standard sample data mimicking LLM output."""
    return [
        {
            "Partnumber": {
                "part_number": "ABC-123",
                "part_number_type": "TypeA",
                "series_name": "SeriesX"
            },
            "Brand": {"brand_name_common": "Acme"},
            "Category": {"category_name_common": "Widgets"},
            "Spec": [
                {
                    "spec_type": "Physical",
                    "spec_name_common": "Length",
                    "spec_value": "10",
                    "spec_unit": "mm"
                }
            ],
            "Image": {}  # Empty to test fallback or defaults
        }
    ]

@pytest.fixture
def sample_data_with_llm_images():
    """Provides sample data that includes images extracted by the LLM."""
    return [
        {
            "Partnumber": {"part_number": "IMG-999"},
            "Image": {
                "image_alt": ["LLM Alt Text"],
                "image_pass": ["http://llm-image.com/1.jpg"]
            }
        }
    ]

@pytest.fixture
def mock_image_reader_module():
    """
    Creates a mock for the optional src.utils.image_reader module.
    This simulates the module existing and returning valid data.
    """
    mock_module = MagicMock()
    # Setup default return values
    mock_module.find_txt_file_for_product.return_value = "dummy/path/images.txt"
    mock_module.read_image_data_from_txt.return_value = {
        'image_alt': ['Txt Alt'],
        'image_pass': ['txt_image.jpg']
    }
    return mock_module

# --- Tests ---

def test_create_new_excel_file(tmp_path, sample_data):
    """Test that a new Excel file is created with correct sheet name and headers."""
    output_file = tmp_path / "test_output.xlsx"
    
    # Run function
    result = flatten_extracted_data_to_excel(
        sample_data, 
        str(output_file)
    )

    assert result is True
    assert os.path.exists(output_file)

    # Verify Excel content
    wb = load_workbook(output_file)
    assert "Sheet1" in wb.sheetnames
    ws = wb["Sheet1"]

    # Check Headers (Fixed + Dynamic)
    headers = [cell.value for cell in ws[1]]
    assert "part_number" in headers
    assert "spec_name_common_1" in headers
    
    # Check Data
    assert ws.cell(row=2, column=headers.index("part_number") + 1).value == "ABC-123"
    assert ws.cell(row=2, column=headers.index("brand_name_common") + 1).value == "Acme"

def test_append_to_existing_excel_file(tmp_path, sample_data):
    """Test that data is appended to an existing file."""
    output_file = tmp_path / "append_test.xlsx"
    
    # First write
    flatten_extracted_data_to_excel(sample_data, str(output_file))
    
    # Second write (different data)
    new_data = [{"Partnumber": {"part_number": "XYZ-789"}}]
    flatten_extracted_data_to_excel(new_data, str(output_file))

    wb = load_workbook(output_file)
    ws = wb.active
    
    # Should be Header + Row1 + Row2 = 3 rows
    assert ws.max_row == 3
    headers = [cell.value for cell in ws[1]]
    assert ws.cell(row=3, column=headers.index("part_number") + 1).value == "XYZ-789"

def test_dynamic_columns_expansion(tmp_path):
    """Test that headers update when new specs appear in subsequent writes."""
    output_file = tmp_path / "dynamic_cols.xlsx"

    # Row 1 has 1 spec
    data_1 = [{
        "Partnumber": {"part_number": "P1"},
        "Spec": [{"spec_name_common": "Color", "spec_value": "Red"}]
    }]
    flatten_extracted_data_to_excel(data_1, str(output_file))

    # Row 2 has 2 specs
    data_2 = [{
        "Partnumber": {"part_number": "P2"},
        "Spec": [
            {"spec_name_common": "Color", "spec_value": "Blue"},
            {"spec_name_common": "Weight", "spec_value": "1kg"}
        ]
    }]
    flatten_extracted_data_to_excel(data_2, str(output_file))

    wb = load_workbook(output_file)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]

    # Check that headers for spec 2 were added
    assert "spec_name_common_1" in headers
    assert "spec_name_common_2" in headers

def test_image_priority_llm_over_txt(tmp_path, sample_data_with_llm_images, mock_image_reader_module):
    """
    Test that if LLM provides images, they are used even if 
    a .txt file is found (NSK scenario).
    """
    output_file = tmp_path / "image_priority.xlsx"

    # Patch sys.modules to simulate successful import of image_reader
    with patch.dict(sys.modules, {'src.utils.image_reader': mock_image_reader_module}):
        flatten_extracted_data_to_excel(
            sample_data_with_llm_images, 
            str(output_file), 
            product_series="SeriesX"
        )

    wb = load_workbook(output_file)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]
    
    alt_idx = headers.index("image_alt") + 1
    pass_idx = headers.index("image_pass") + 1

    # Should contain LLM data, NOT Txt data
    val_alt = ws.cell(row=2, column=alt_idx).value
    val_pass = ws.cell(row=2, column=pass_idx).value

    assert "LLM Alt Text" in val_alt
    assert "Txt Alt" not in val_alt

def test_image_fallback_to_txt_file(tmp_path, sample_data, mock_image_reader_module):
    """
    Test that if LLM provides NO images, data is read from .txt file 
    (MISUMI scenario).
    """
    output_file = tmp_path / "image_fallback.xlsx"

    with patch.dict(sys.modules, {'src.utils.image_reader': mock_image_reader_module}):
        flatten_extracted_data_to_excel(
            sample_data, # Has empty 'Image' dict
            str(output_file), 
            product_series="SeriesX"
        )

    wb = load_workbook(output_file)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]
    
    alt_idx = headers.index("image_alt") + 1
    val_alt = ws.cell(row=2, column=alt_idx).value

    # Should contain Txt data
    assert "Txt Alt" in val_alt

def test_image_reader_import_error(tmp_path, sample_data):
    """
    Test that the code handles the absence of src.utils.image_reader 
    gracefully (ImportError).
    """
    output_file = tmp_path / "no_module.xlsx"

    # Patch sys.modules to simulate ImportError by removing the module if it exists
    with patch.dict(sys.modules):
        sys.modules.pop('src.utils.image_reader', None)
        
        # We also need to patch the actual import statement inside the function
        # since simply popping from sys.modules might not stop a fresh import attempt.
        # However, purely removing it often works. If not, we explicitly raise ImportError.
        with patch('builtins.__import__', side_effect=ImportError("No module")):
             # We only want to fail the specific import, but mocking builtin import is risky.
             # Better strategy: logic relies on `try: from ...`. 
             # If the test env doesn't have src.utils.image_reader, this happens naturally.
             # If it DOES, we force failure.
             pass

    # Actually, simpler way: The code catches ImportError. 
    # If we run this in an environment where src.utils.image_reader MIGHT exist,
    # we can force the "product_series" arg to trigger the logic, 
    # but patch the specific function calls to raise ImportError or fail the import.
    
    # Let's assume the module might not exist in the test runner. 
    # If it does, we can patch `find_txt_file_for_product` to ensure it wasn't called 
    # OR rely on the fact that if we don't mock it, it might fail or return None.
    
    # Safe approach: Just run it. If it fails to import, it catches and logs warning.
    # We verify the Excel is written with empty images.
    
    # Force the local import to fail by patching `builtins.__import__` specifically for that module
    # is hard. Instead, let's verify that even if we provide a product_series,
    # if the module is missing (or mocked to be missing), it proceeds.
    
    with patch.dict(sys.modules):
        if 'src.utils.image_reader' in sys.modules:
            del sys.modules['src.utils.image_reader']
        
        # We also need to ensure it can't be re-imported. 
        # A mock that raises ImportError when accessed:
        sys.modules['src.utils.image_reader'] = None 

        # Note: Setting to None causes ModuleNotFoundError in Python 3, which inherits from ImportError
        
        try:
            flatten_extracted_data_to_excel(sample_data, str(output_file), product_series="SeriesX")
        except Exception:
            pytest.fail("Should not raise exception on missing image_reader")

    wb = load_workbook(output_file)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]
    val = ws.cell(row=2, column=headers.index("image_alt") + 1).value
    assert val == "[]"

def test_sheet_naming_convention(tmp_path, sample_data):
    """Test that sheet follows Sequential naming (Sheet1)."""
    output_file = tmp_path / "sheet_name.xlsx"
    
    flatten_extracted_data_to_excel(sample_data, str(output_file))
    
    wb = load_workbook(output_file)
    # Logic: ws.title = f'Sheet{len(wb.sheetnames)}'
    # New workbook has 1 sheet. len=1. Name should be Sheet1.
    assert "Sheet1" in wb.sheetnames
    assert "Sheet" not in wb.sheetnames # Default should be renamed

def test_file_permission_error(tmp_path, sample_data):
    """Test error handling when file cannot be saved."""
    output_file = tmp_path / "read_only.xlsx"
    
    # Create a directory with the same name to force an IsADirectoryError (or similar OS error)
    os.makedirs(output_file)
    
    # Capture stdout or check return value
    result = flatten_extracted_data_to_excel(sample_data, str(output_file))
    
    assert result is False