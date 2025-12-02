import os
import logging
from logging.handlers import RotatingFileHandler
from unittest.mock import MagicMock
import pytest

import src.utils.config_loader as cfg_module
from src.utils.config_loader import load_config, setup_logging


def _get_fmt(handler: logging.Handler) -> str:
    fmt = getattr(getattr(handler, "formatter", None), "_style", None)
    if fmt is not None:
        return handler.formatter._style._fmt
    # Fallback for older Python
    return handler.formatter._fmt


def test_load_config_success(tmp_path, monkeypatch):
    # Prepare config/crawler directory relative to CWD (function uses relative path)
    monkeypatch.chdir(tmp_path)
    cfg_dir = tmp_path / "config" / "crawler"
    cfg_dir.mkdir(parents=True)

    # Write a YAML file
    (cfg_dir / "mycfg.yaml").write_text("foo: 1\nbar: baz\n", encoding="utf-8")

    data = load_config("mycfg")
    assert data == {"foo": 1, "bar": "baz"}


def test_load_config_missing_raises(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    
    with pytest.raises(FileNotFoundError) as exc:
        load_config("missing")
    
    # FIX: Construct the path dynamically using the OS separator
    expected_path = os.path.join("config", "crawler", "missing.yaml")
    
    # Ensure the error message includes the expected path
    assert expected_path in str(exc.value)


def test_setup_logging_creates_handlers_and_sets_level(tmp_path, monkeypatch):
    # Use a dedicated logger instance to avoid interfering with pytest's root logger
    test_logger = logging.Logger("test_logger_isolated")
    monkeypatch.setattr(cfg_module.logging, "getLogger", lambda: test_logger)

    log_dir = tmp_path / "logs"
    logger = setup_logging("app", str(log_dir))

    # Directory created
    assert log_dir.exists()

    # Handlers added exactly once
    assert len(logger.handlers) == 2
    types = {type(h) for h in logger.handlers}
    assert logging.StreamHandler in types
    assert RotatingFileHandler in types

    # Level set to INFO
    assert logger.level == logging.INFO

    # Check file handler specifics
    file_handler = next(h for h in logger.handlers if isinstance(h, RotatingFileHandler))
    expected_log_path = os.path.abspath(os.path.join(str(log_dir), "app.log"))
    assert os.path.abspath(file_handler.baseFilename) == expected_log_path
    assert file_handler.maxBytes == 10 * 1024 * 1024
    assert file_handler.backupCount == 5

    # Check formatters for both handlers
    expected_fmt = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    for h in logger.handlers:
        assert _get_fmt(h) == expected_fmt


def test_setup_logging_no_duplicate_handlers_on_second_call(tmp_path, monkeypatch):
    test_logger = logging.Logger("test_logger_no_dupes")
    monkeypatch.setattr(cfg_module.logging, "getLogger", lambda: test_logger)

    log_dir1 = tmp_path / "logs1"
    log_dir2 = tmp_path / "logs2"

    setup_logging("first", str(log_dir1))
    assert log_dir1.exists()
    first_count = len(test_logger.handlers)
    assert first_count == 2  # one stream + one rotating file

    # Second call should not add more handlers
    setup_logging("second", str(log_dir2))
    assert log_dir2.exists()  # directory still created even if handlers exist
    assert len(test_logger.handlers) == first_count


def test_setup_logging_respects_preexisting_handlers(tmp_path, monkeypatch):
    # Pre-populate handlers and ensure setup_logging doesn't add more
    test_logger = logging.Logger("test_logger_preexisting")
    test_logger.addHandler(logging.StreamHandler())  # already has one handler
    monkeypatch.setattr(cfg_module.logging, "getLogger", lambda: test_logger)

    log_dir = tmp_path / "logs"
    setup_logging("any", str(log_dir))

    # Still only the pre-existing one
    assert len(test_logger.handlers) == 1
    assert log_dir.exists()