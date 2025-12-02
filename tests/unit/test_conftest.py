# File: test_conftest_fixtures.py

from unittest.mock import Mock

def test_mock_redis_fixture(mock_redis):
    """
    Verify that the mock_redis fixture returns a correctly configured Mock object
    suitable for simulating a Redis client.
    """
    # 1. Assert it is an instance of a Mock
    assert isinstance(mock_redis, Mock)
    
    # 2. Assert basic mock behavior: setting and retrieving a value
    mock_redis.get.return_value = b'test_data'
    result = mock_redis.get('some_key')
    
    assert result == b'test_data'
    
    # 3. Assert the mock method was called correctly
    mock_redis.get.assert_called_once_with('some_key')


def test_sample_config_fixture(sample_config):
    """
    Verify the structure, keys, and values of the sample_config dictionary.
    """
    # 1. Assert it is a dictionary
    assert isinstance(sample_config, dict)
    
    # 2. Assert all expected configuration keys are present
    expected_keys = ["url", "max_depth", "timeout"]
    for key in expected_keys:
        assert key in sample_config
    
    # 3. Assert values are of the correct type and content
    assert sample_config["url"] == "https://example.com"
    assert isinstance(sample_config["max_depth"], int)
    assert sample_config["max_depth"] == 2
    assert isinstance(sample_config["timeout"], int)
    assert sample_config["timeout"] == 30000


def test_sample_prompt_fixture(sample_prompt):
    """
    Verify the type and content of the sample_prompt string fixture.
    """
    # 1. Assert it is a string
    assert isinstance(sample_prompt, str)
    
    # 2. Assert the content is correct
    expected_prompt = "Extract all product information from the page."
    assert sample_prompt == expected_prompt
    assert len(sample_prompt) > 0