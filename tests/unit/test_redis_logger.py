"""
Pytest test suite for redis_logger.py module.
Tests Redis logging handler and logger configuration.
"""

import pytest
import logging
from unittest.mock import Mock, patch, MagicMock, call
import redis

# Adjust import path based on your project structure
from src.utils.redis_logger import (
    RedisLogHandler,
    get_redis_logger
)


class TestRedisLogHandler:
    """Tests for RedisLogHandler class."""
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_init_default_parameters(self, mock_redis):
        """Test RedisLogHandler initialization with default parameters."""
        job_id = "test_job_123"
        
        handler = RedisLogHandler(job_id)
        
        # Verify Redis client was created with default parameters
        mock_redis.assert_called_once_with(host='redis', port=6379, db=0)
        assert handler.job_id == job_id
        assert handler.redis_client is not None
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_init_custom_parameters(self, mock_redis):
        """Test RedisLogHandler initialization with custom parameters."""
        job_id = "test_job_456"
        custom_host = "custom-redis-host"
        custom_port = 6380
        
        handler = RedisLogHandler(job_id, host=custom_host, port=custom_port)
        
        # Verify Redis client was created with custom parameters
        mock_redis.assert_called_once_with(host=custom_host, port=custom_port, db=0)
        assert handler.job_id == job_id
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_init_inherits_from_logging_handler(self, mock_redis):
        """Test that RedisLogHandler properly inherits from logging.Handler."""
        handler = RedisLogHandler("test_job")
        
        assert isinstance(handler, logging.Handler)
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_emit_publishes_to_redis(self, mock_redis):
        """Test that emit method publishes log records to Redis."""
        job_id = "test_job_789"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        
        # Create a log record
        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="Test log message",
            args=(),
            exc_info=None
        )
        
        # Set a formatter
        formatter = logging.Formatter('%(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        
        # Emit the record
        handler.emit(record)
        
        # Verify publish was called with correct channel and message
        expected_channel = f"job:{job_id}:logs"
        mock_redis_instance.publish.assert_called_once()
        call_args = mock_redis_instance.publish.call_args[0]
        assert call_args[0] == expected_channel
        assert "INFO" in call_args[1]
        assert "Test log message" in call_args[1]
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_emit_formats_record_correctly(self, mock_redis):
        """Test that emit method properly formats log records."""
        job_id = "test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        formatter = logging.Formatter('%(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        
        record = logging.LogRecord(
            name="my_logger",
            level=logging.ERROR,
            pathname="test.py",
            lineno=20,
            msg="Error occurred",
            args=(),
            exc_info=None
        )
        
        handler.emit(record)
        
        # Verify the formatted message contains expected parts
        published_message = mock_redis_instance.publish.call_args[0][1]
        assert "my_logger" in published_message
        assert "ERROR" in published_message
        assert "Error occurred" in published_message
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_emit_with_different_log_levels(self, mock_redis):
        """Test emit with different logging levels."""
        job_id = "test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        formatter = logging.Formatter('%(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        
        # Test different log levels
        levels = [
            (logging.DEBUG, "DEBUG", "Debug message"),
            (logging.INFO, "INFO", "Info message"),
            (logging.WARNING, "WARNING", "Warning message"),
            (logging.ERROR, "ERROR", "Error message"),
            (logging.CRITICAL, "CRITICAL", "Critical message")
        ]
        
        for level, level_name, message in levels:
            record = logging.LogRecord(
                name="test",
                level=level,
                pathname="test.py",
                lineno=1,
                msg=message,
                args=(),
                exc_info=None
            )
            handler.emit(record)
        
        # Verify all levels were published
        assert mock_redis_instance.publish.call_count == len(levels)
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_emit_with_formatted_message(self, mock_redis):
        """Test emit with formatted log messages (using args)."""
        job_id = "test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        formatter = logging.Formatter('%(message)s')
        handler.setFormatter(formatter)
        
        # Create record with formatting args
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="User %s logged in from %s",
            args=("john_doe", "192.168.1.1"),
            exc_info=None
        )
        
        handler.emit(record)
        
        published_message = mock_redis_instance.publish.call_args[0][1]
        assert "User john_doe logged in from 192.168.1.1" in published_message
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_emit_channel_format(self, mock_redis):
        """Test that emit publishes to correct channel format."""
        job_id = "job_abc_123"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        handler.setFormatter(logging.Formatter('%(message)s'))
        
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None
        )
        
        handler.emit(record)
        
        expected_channel = f"job:{job_id}:logs"
        actual_channel = mock_redis_instance.publish.call_args[0][0]
        assert actual_channel == expected_channel
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_emit_without_formatter(self, mock_redis):
        """Test emit without explicitly setting a formatter."""
        job_id = "test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        # Don't set a formatter - should use default
        
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None
        )
        
        handler.emit(record)
        
        # Should still publish (with default formatting)
        mock_redis_instance.publish.assert_called_once()
        assert "Test message" in mock_redis_instance.publish.call_args[0][1]
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_redis_connection_error_handling(self, mock_redis):
        """Test behavior when Redis connection fails during initialization."""
        mock_redis.side_effect = redis.ConnectionError("Cannot connect to Redis")
        
        with pytest.raises(redis.ConnectionError):
            handler = RedisLogHandler("test_job")


class TestGetRedisLogger:
    """Tests for get_redis_logger function."""
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_basic(self, mock_get_logger, mock_handler):
        """Test basic logger creation and configuration."""
        job_id = "test_job_001"
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        mock_logger.handlers = []
        
        logger = get_redis_logger(job_id)
        
        # Verify logger was retrieved with correct name
        mock_get_logger.assert_called_once_with(f"redis_logger_{job_id}")
        
        # Verify logger level was set
        mock_logger.setLevel.assert_called_once_with(logging.INFO)
        
        # Verify handler was created
        mock_handler.assert_called_once_with(job_id)
        
        # Verify handler was added to logger
        mock_logger.addHandler.assert_called_once()
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_sets_formatter(self, mock_get_logger, mock_handler):
        """Test that logger sets correct formatter."""
        job_id = "test_job_002"
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        mock_logger.handlers = []
        mock_handler_instance = MagicMock()
        mock_handler.return_value = mock_handler_instance
        
        logger = get_redis_logger(job_id)
        
        # Verify formatter was set on handler
        mock_handler_instance.setFormatter.assert_called_once()
        formatter_arg = mock_handler_instance.setFormatter.call_args[0][0]
        assert isinstance(formatter_arg, logging.Formatter)
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_formatter_format(self, mock_get_logger, mock_handler):
        """Test that formatter has correct format string."""
        job_id = "test_job_003"
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        mock_logger.handlers = []
        mock_handler_instance = MagicMock()
        mock_handler.return_value = mock_handler_instance
        
        logger = get_redis_logger(job_id)
        
        formatter = mock_handler_instance.setFormatter.call_args[0][0]
        expected_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        assert formatter._fmt == expected_format
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_does_not_add_duplicate_handlers(self, mock_get_logger, mock_handler):
        """Test that handler is not added if logger already has handlers."""
        job_id = "test_job_004"
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        # Simulate logger already having handlers
        existing_handler = MagicMock()
        mock_logger.handlers = [existing_handler]
        
        logger = get_redis_logger(job_id)
        
        # Handler should NOT be added
        mock_logger.addHandler.assert_not_called()
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_returns_logger(self, mock_get_logger, mock_handler):
        """Test that function returns the logger instance."""
        job_id = "test_job_005"
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        mock_logger.handlers = []
        
        result = get_redis_logger(job_id)
        
        assert result == mock_logger
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_unique_logger_names(self, mock_get_logger, mock_handler):
        """Test that different job IDs create different logger names."""
        job_id_1 = "job_001"
        job_id_2 = "job_002"
        
        mock_logger = MagicMock()
        mock_logger.handlers = []
        mock_get_logger.return_value = mock_logger
        
        get_redis_logger(job_id_1)
        get_redis_logger(job_id_2)
        
        # Verify getLogger was called with different names
        calls = mock_get_logger.call_args_list
        assert calls[0][0][0] == f"redis_logger_{job_id_1}"
        assert calls[1][0][0] == f"redis_logger_{job_id_2}"
    
    @patch('src.utils.redis_logger.RedisLogHandler')
    @patch('src.utils.redis_logger.logging.getLogger')
    def test_get_redis_logger_level_is_info(self, mock_get_logger, mock_handler):
        """Test that logger level is set to INFO."""
        job_id = "test_job"
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        mock_logger.handlers = []
        
        get_redis_logger(job_id)
        
        mock_logger.setLevel.assert_called_once_with(logging.INFO)


class TestIntegration:
    """Integration tests for redis_logger module."""
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_end_to_end_logging_flow(self, mock_redis):
        """Test complete flow from logger creation to log emission."""
        job_id = "integration_test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        # Get logger
        logger = get_redis_logger(job_id)
        
        # Log messages at different levels
        logger.info("Info message")
        logger.warning("Warning message")
        logger.error("Error message")
        
        # Verify messages were published to Redis
        assert mock_redis_instance.publish.call_count == 3
        
        # Verify channel format
        for call_args in mock_redis_instance.publish.call_args_list:
            channel = call_args[0][0]
            assert channel == f"job:{job_id}:logs"
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_logger_reuse_does_not_duplicate_handlers(self, mock_redis):
        """Test that getting the same logger multiple times doesn't duplicate handlers."""
        job_id = "reuse_test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        # Get logger multiple times
        logger1 = get_redis_logger(job_id)
        logger2 = get_redis_logger(job_id)
        logger3 = get_redis_logger(job_id)
        
        # All should be the same logger instance
        assert logger1 is logger2
        assert logger2 is logger3
        
        # Should only have one handler
        assert len(logger1.handlers) == 1
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_multiple_jobs_separate_channels(self, mock_redis):
        """Test that different jobs publish to separate channels."""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        job_id_1 = "job_alpha"
        job_id_2 = "job_beta"
        
        logger1 = get_redis_logger(job_id_1)
        logger2 = get_redis_logger(job_id_2)
        
        logger1.info("Message from job alpha")
        logger2.info("Message from job beta")
        
        # Verify two publishes to different channels
        assert mock_redis_instance.publish.call_count == 2
        
        channels = [call[0][0] for call in mock_redis_instance.publish.call_args_list]
        assert f"job:{job_id_1}:logs" in channels
        assert f"job:{job_id_2}:logs" in channels
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_formatted_log_messages(self, mock_redis):
        """Test that formatted log messages are properly published."""
        job_id = "format_test_job"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        logger = get_redis_logger(job_id)
        
        # Log with formatting
        user = "test_user"
        action = "login"
        logger.info(f"User {user} performed {action}")
        
        published_message = mock_redis_instance.publish.call_args[0][1]
        assert "test_user" in published_message
        assert "login" in published_message
        assert "INFO" in published_message


class TestEdgeCases:
    """Tests for edge cases and error conditions."""
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_handler_with_empty_job_id(self, mock_redis):
        """Test handler creation with empty job ID."""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler("")
        
        assert handler.job_id == ""
        # Should still create valid channel name
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None
        )
        handler.setFormatter(logging.Formatter('%(message)s'))
        handler.emit(record)
        
        # Channel should be "job::logs"
        expected_channel = "job::logs"
        actual_channel = mock_redis_instance.publish.call_args[0][0]
        assert actual_channel == expected_channel
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_handler_with_special_characters_in_job_id(self, mock_redis):
        """Test handler with special characters in job ID."""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        job_id = "job-123:test@special#chars"
        handler = RedisLogHandler(job_id)
        
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None
        )
        handler.setFormatter(logging.Formatter('%(message)s'))
        handler.emit(record)
        
        # Channel should preserve special characters
        expected_channel = f"job:{job_id}:logs"
        actual_channel = mock_redis_instance.publish.call_args[0][0]
        assert actual_channel == expected_channel
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_log_with_unicode_characters(self, mock_redis):
        """Test logging messages with Unicode characters."""
        job_id = "unicode_test"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        logger = get_redis_logger(job_id)
        
        # Log message with Unicode
        logger.info("テストメッセージ 🚀 Unicode test")
        
        published_message = mock_redis_instance.publish.call_args[0][1]
        assert "テストメッセージ" in published_message
        assert "🚀" in published_message
    
    @patch('src.utils.redis_logger.redis.Redis')
    def test_log_with_very_long_message(self, mock_redis):
        """Test logging very long messages."""
        job_id = "long_message_test"
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        logger = get_redis_logger(job_id)
        
        # Create a very long message
        long_message = "A" * 10000
        logger.info(long_message)
        
        # Should still publish
        mock_redis_instance.publish.assert_called_once()
        published_message = mock_redis_instance.publish.call_args[0][1]
        assert long_message in published_message


# Fixtures
@pytest.fixture
def mock_redis_client():
    """Fixture for mocked Redis client."""
    with patch('src.utils.redis_logger.redis.Redis') as mock:
        mock_instance = MagicMock()
        mock.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def sample_log_record():
    """Fixture for a sample log record."""
    return logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="Sample log message",
        args=(),
        exc_info=None
    )


# Parametrized tests
class TestParametrizedLogging:
    """Parametrized tests for various logging scenarios."""
    
    @pytest.mark.parametrize("log_level,level_name", [
        (logging.DEBUG, "DEBUG"),
        (logging.INFO, "INFO"),
        (logging.WARNING, "WARNING"),
        (logging.ERROR, "ERROR"),
        (logging.CRITICAL, "CRITICAL"),
    ])
    @patch('src.utils.redis_logger.redis.Redis')
    def test_all_log_levels(self, mock_redis, log_level, level_name):
        """Test logging at all standard log levels."""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler("test_job")
        handler.setFormatter(logging.Formatter('%(levelname)s - %(message)s'))
        
        record = logging.LogRecord(
            name="test",
            level=log_level,
            pathname="test.py",
            lineno=1,
            msg=f"{level_name} message",
            args=(),
            exc_info=None
        )
        
        handler.emit(record)
        
        published_message = mock_redis_instance.publish.call_args[0][1]
        assert level_name in published_message
    
    @pytest.mark.parametrize("job_id", [
        "simple_job",
        "job-with-dashes",
        "job_with_underscores",
        "job.with.dots",
        "job123456",
        "UPPERCASE_JOB",
    ])
    @patch('src.utils.redis_logger.redis.Redis')
    def test_various_job_id_formats(self, mock_redis, job_id):
        """Test handler with various job ID formats."""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        handler = RedisLogHandler(job_id)
        
        assert handler.job_id == job_id
        
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None
        )
        handler.setFormatter(logging.Formatter('%(message)s'))
        handler.emit(record)
        
        expected_channel = f"job:{job_id}:logs"
        actual_channel = mock_redis_instance.publish.call_args[0][0]
        assert actual_channel == expected_channel