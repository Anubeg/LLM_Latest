import os
import pytest
from unittest.mock import MagicMock, patch, mock_open, ANY

# Import the module under test
# Assumes the file is at src/utils/extraction_pipeline.py
from src.utils.extraction_pipeline import process_single_file, run_extraction_pipeline

# --- Fixtures ---

@pytest.fixture
def mock_dependencies():
    """
    Patches all external dependencies used in extraction_pipeline.py.
    Returns a dictionary of mocks for assertion checking.
    """
    with patch('src.utils.extraction_pipeline.extract_structured_data') as mock_llm, \
         patch('src.utils.extraction_pipeline.flatten_extracted_data_to_excel') as mock_excel, \
         patch('src.utils.extraction_pipeline.find_data_files') as mock_find_files, \
         patch('src.utils.extraction_pipeline.clean_filename', side_effect=lambda x: x.replace(" ", "_")), \
         patch('src.utils.extraction_pipeline.save_json_backup') as mock_save_json, \
         patch('src.utils.extraction_pipeline.log_extraction_result') as mock_log, \
         patch('src.utils.extraction_pipeline.is_already_extracted') as mock_is_extracted, \
         patch('src.utils.extraction_pipeline.validate_required_fields') as mock_validate, \
         patch('src.utils.extraction_pipeline.extract_breadcrumb_path_from_html') as mock_breadcrumb, \
         patch('src.utils.extraction_pipeline.trim_breadcrumb_path') as mock_trim:

        # Setup default happy path behaviors
        mock_is_extracted.return_value = False
        mock_breadcrumb.return_value = ["Category", "SubCategory"]
        mock_trim.return_value = ["Category", "SubCategory"]
        mock_llm.return_value = {
            "Partnumber": {"part_number": "ABC-123"}, 
            "Spec": [{"spec_name": "Length", "spec_value": "10mm"}]
        }
        mock_validate.return_value = (True, [])
        mock_save_json.return_value = True
        mock_excel.return_value = True
        mock_find_files.return_value = []

        yield {
            'llm': mock_llm,
            'excel': mock_excel,
            'find_files': mock_find_files,
            'save_json': mock_save_json,
            'log': mock_log,
            'is_extracted': mock_is_extracted,
            'validate': mock_validate,
            'breadcrumb': mock_breadcrumb
        }

@pytest.fixture
def sample_html():
    return """
    <html>
        <head><title>Product ABC-123 Specification</title></head>
        <body>
            <div class="breadcrumb">Home > Category > SubCategory</div>
            <div class="spec-table">Length: 10mm</div>
        </body>
    </html>
    """

# --- Tests for process_single_file ---

def test_process_single_file_happy_path(mock_dependencies, sample_html):
    """Test the complete successful flow of processing a file."""
    
    file_path = "/crawled_results/Category/ProductA/cleaned_html/item1.html"
    extracted_dir = "/output/json"
    excel_dir = "/output/excel"

    # Mock file reading
    with patch("builtins.open", mock_open(read_data=sample_html)):
        success, error_msg, category = process_single_file(
            file_path, extracted_dir, excel_dir
        )

    assert success is True
    assert error_msg == ""
    assert category == "SubCategory"
    
    # Verify LLM was called
    mock_dependencies['llm'].assert_called_once()
    # Verify Saving
    mock_dependencies['save_json'].assert_called_once()
    mock_dependencies['excel'].assert_called_once()
    # Verify Logging Success
    mock_dependencies['log'].assert_called_with(
        ANY, "ProductA", "item1.html", "Success", "ABC-123", 1
    )

def test_process_skip_if_already_extracted(mock_dependencies):
    """Test that processing is skipped if the log says it's done."""
    
    # Setup mock to say "Yes, already extracted"
    mock_dependencies['is_extracted'].return_value = True

    file_path = "/path/to/file.html"
    
    success, error_msg, category = process_single_file(
        file_path, "/json", "/excel"
    )

    # Should return True (as in "nothing went wrong"), but skip LLM
    assert success is True
    mock_dependencies['llm'].assert_not_called()

def test_process_detect_404_page(mock_dependencies):
    """Test that 404 pages are detected and flagged as failed."""
    
    html_404 = "<html><head><title>404 Page Not Found</title></head><body></body></html>"
    
    with patch("builtins.open", mock_open(read_data=html_404)):
        success, error_msg, _ = process_single_file(
            "/path/file.html", "/json", "/excel"
        )

    assert success is False
    assert "404" in error_msg
    mock_dependencies['llm'].assert_not_called()
    # Verify failed log
    mock_dependencies['log'].assert_called()
    assert mock_dependencies['log'].call_args[0][3] == "Failed"

def test_process_detect_homepage(mock_dependencies):
    """Test that generic homepage content is rejected."""
    
    html_home = "<html><head><title>Welcome to Industrial Components Supply</title></head><body></body></html>"
    
    with patch("builtins.open", mock_open(read_data=html_home)):
        success, error_msg, _ = process_single_file(
            "/path/file.html", "/json", "/excel"
        )

    assert success is False
    assert "Homepage HTML" in error_msg
    mock_dependencies['llm'].assert_not_called()

def test_process_llm_failure(mock_dependencies, sample_html):
    """Test handling of empty result from LLM."""
    
    # LLM returns None or empty dict
    mock_dependencies['llm'].return_value = None

    with patch("builtins.open", mock_open(read_data=sample_html)):
        success, error_msg, _ = process_single_file(
            "/path/file.html", "/json", "/excel"
        )

    assert success is False
    assert "Failed to extract data" in error_msg
    mock_dependencies['excel'].assert_not_called()

def test_process_validation_failure(mock_dependencies, sample_html):
    """Test handling of missing required fields."""
    
    # Validation returns False
    mock_dependencies['validate'].return_value = (False, ["part_number"])

    with patch("builtins.open", mock_open(read_data=sample_html)):
        success, error_msg, _ = process_single_file(
            "/path/file.html", "/json", "/excel"
        )

    assert success is False
    assert "Missing required fields" in error_msg
    mock_dependencies['excel'].assert_not_called()

def test_process_user_provided_category(mock_dependencies, sample_html):
    """Test that user provided category overrides HTML extraction."""
    
    with patch("builtins.open", mock_open(read_data=sample_html)):
        _, _, category = process_single_file(
            "/path/file.html", "/json", "/excel",
            user_provided_category="UserDefinedCat"
        )

    assert category == "UserDefinedCat"
    # Breadcrumb extractor should NOT be called if user provides category
    # (or rather, the logic prioritizes user input)
    # Based on code: if user_provided_category: parent_category = ... else: extract...
    mock_dependencies['breadcrumb'].assert_not_called()

def test_process_breadcrumb_fallback_logic(mock_dependencies, sample_html):
    """
    Test the logic where it searches sibling files if the current file 
    has no breadcrumb.
    """
    # 1. First call for current file returns None
    # 2. Loop finds sibling file
    # 3. Second call for sibling file returns Valid Breadcrumb
    mock_dependencies['breadcrumb'].side_effect = [None, ["Sibling", "Breadcrumb"]]
    
    # Mock os.listdir to return current file + one sibling
    with patch("os.listdir", return_value=["current.html", "sibling.html"]), \
         patch("builtins.open", mock_open(read_data=sample_html)):
        
        _, _, category = process_single_file(
            "/path/current.html", "/json", "/excel"
        )

    assert category == "Breadcrumb"

# --- Tests for run_extraction_pipeline (Integration/Flow) ---

def test_run_pipeline_no_files_found(mock_dependencies, capsys):
    """Test pipeline exits if no files found."""
    mock_dependencies['find_files'].return_value = []
    
    with patch("builtins.input", return_value=""):
        run_extraction_pipeline("/crawl", "/json", "/excel")
    
    captured = capsys.readouterr()
    assert "No HTML files found" in captured.out

def test_run_pipeline_user_confirms_processing(mock_dependencies):
    """Test pipeline flow when user confirms 'y'."""
    
    # Mock finding 10 files
    mock_files = [f"/path/file{i}.html" for i in range(10)]
    mock_dependencies['find_files'].return_value = mock_files
    
    # Mock process_single_file locally within the test module scope
    # Note: We need to patch where run_extraction_pipeline imports it from
    with patch('src.utils.extraction_pipeline.process_single_file') as mock_process:
        mock_process.return_value = (True, "", "Cat")
        
        # User inputs: 
        # 1. Category (Empty/Enter) -> Auto detect
        # 2. Process all? -> 'y'
        with patch("builtins.input", side_effect=["", "y"]):
            run_extraction_pipeline("/crawl", "/json", "/excel", limit=None)
            
        # Should process all 10 files
        assert mock_process.call_count == 10

def test_run_pipeline_auto_yes_skips_prompt(mock_dependencies):
    """Test auto_yes=True skips user confirmation."""
    
    mock_files = [f"/path/file{i}.html" for i in range(10)]
    mock_dependencies['find_files'].return_value = mock_files
    
    with patch('src.utils.extraction_pipeline.process_single_file') as mock_process:
        mock_process.return_value = (True, "", "Cat")
        
        # User input only for Category (Enter), no prompt for 'y/n' because auto_yes=True
        with patch("builtins.input", side_effect=[""]):
            run_extraction_pipeline("/crawl", "/json", "/excel", limit=None, auto_yes=True)
            
        assert mock_process.call_count == 10