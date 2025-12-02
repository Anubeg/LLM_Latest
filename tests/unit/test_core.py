import os
from unittest.mock import MagicMock, AsyncMock, call
import pytest

# Import your module and class from src/core/core.py
import src.core.core as core_module
from src.core.core import MultiLevelCrawler


# -------------------------
# Helpers / Test Doubles
# -------------------------

class DummyAsyncWebCrawler:
    def __init__(self, config=None):
        self.config = config

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class DummyConfigHandler:
    def __init__(self, config=None, browser_config=None, website_id="misumi"):
        self.config = config or {"some": "cfg"}
        self._browser_config = browser_config or {}
        self._website_id = website_id

    def get_website_config(self):
        return {"website_id": self._website_id}

    def get_browser_config(self):
        return self._browser_config

    def get_website_id(self):
        return self._website_id


class DummyBrowserConfig:
    def __init__(self, headless, user_agent_mode, java_script_enabled, viewport):
        self.headless = headless
        self.user_agent_mode = user_agent_mode
        self.java_script_enabled = java_script_enabled
        self.viewport = viewport


# -------------------------
# Fixtures
# -------------------------

@pytest.fixture(autouse=True)
def patch_async_webcrawler(monkeypatch):
    # Prevent real browser usage
    monkeypatch.setattr(core_module, "AsyncWebCrawler", DummyAsyncWebCrawler)


@pytest.fixture
def config_handler():
    return DummyConfigHandler(
        browser_config={
            "user_agent_mode": "fixed",
            "java_script_enabled": True,
            "viewport": {"width": 800, "height": 600},
            # Intentionally not setting "headless" to assert default
        },
        website_id="misumi",
    )


@pytest.fixture
def mock_logger():
    logger = MagicMock()
    logger.log_info = MagicMock()
    logger.log_error = MagicMock()
    return logger


@pytest.fixture
def crawler(config_handler, mock_logger):
    return MultiLevelCrawler(config_handler, logger=mock_logger)


# -------------------------
# Tests
# -------------------------

@pytest.mark.asyncio
async def test_multi_level_crawl_calls_crawl_recursive_and_sets_tracking_logger(tmp_path, crawler, config_handler, mock_logger):
    output_dir = tmp_path / "out"
    crawler.crawl_recursive = AsyncMock()

    await crawler.multi_level_crawl(
        "https://example.com/path",
        str(output_dir),
        max_depth=2,
        extract_with_llm=True,
    )

    # Folder created and tracking logger initialized
    assert output_dir.exists()
    assert crawler.tracking_logger is not None

    # crawl_recursive called with expected args
    call_obj = crawler.crawl_recursive.await_args
    args, kwargs = call_obj.args, call_obj.kwargs

    assert args[0] == "https://example.com/path"
    assert args[1] == "path"  # derived from URL path basename
    assert args[2] == 1       # current_depth starts at 1
    assert args[3] == 2       # max_depth passed through
    assert args[4] == str(output_dir)
    assert args[5] == str(output_dir / "error_logs_recursive.txt")
    assert kwargs["extract_with_llm"] is True
    assert kwargs["website_id"] == config_handler.get_website_id()

    # Logs
    mock_logger.log_info.assert_any_call("🚀 Starting tree-like crawling...")
    mock_logger.log_info.assert_any_call(f"📁 Output folder: {output_dir}")


@pytest.mark.asyncio
async def test_multi_level_crawl_non_url_root_title(tmp_path, crawler):
    output_dir = tmp_path / "out-non-url"
    crawler.crawl_recursive = AsyncMock()

    await crawler.multi_level_crawl(
        "some-input",
        str(output_dir),
        max_depth=1,
        extract_with_llm=False,
    )

    call_obj = crawler.crawl_recursive.await_args
    assert call_obj.args[1] == "Root"  # leaves "Root" when not a URL


def test_get_browser_config_defaults(crawler, monkeypatch):
    # Patch BrowserConfig to a dummy and force empty config
    monkeypatch.setattr(core_module, "BrowserConfig", DummyBrowserConfig)
    crawler.config_handler._browser_config = {}

    cfg = crawler._get_browser_config()
    assert isinstance(cfg, DummyBrowserConfig)

    # According to code: defaults to headless=False
    assert cfg.headless is False
    assert cfg.user_agent_mode == "random"
    assert cfg.java_script_enabled is True
    assert cfg.viewport == {"width": 1920, "height": 1080}


def test_get_browser_config_uses_values_from_handler(crawler, monkeypatch):
    monkeypatch.setattr(core_module, "BrowserConfig", DummyBrowserConfig)
    crawler.config_handler._browser_config = {
        "headless": True,
        "user_agent_mode": "my-agent",
        "java_script_enabled": False,
        "viewport": {"width": 1024, "height": 768},
    }

    cfg = crawler._get_browser_config()
    assert cfg.headless is True
    assert cfg.user_agent_mode == "my-agent"
    assert cfg.java_script_enabled is False
    assert cfg.viewport == {"width": 1024, "height": 768}


@pytest.mark.asyncio
async def test_crawl_recursive_stops_when_exceeds_max_depth(crawler, monkeypatch):
    # Ensure no crawling happens
    awc_mock = MagicMock()
    monkeypatch.setattr(core_module, "AsyncWebCrawler", awc_mock)
    crawler.concurrent_processor.process_multiple_urls_concurrent = AsyncMock()

    await crawler.crawl_recursive(
        "https://example.com",
        "Title",
        current_depth=5,
        max_depth=3,
        base_path="/base",
        log_file_path="/log.txt",
    )

    crawler.concurrent_processor.process_multiple_urls_concurrent.assert_not_awaited()
    awc_mock.assert_not_called()


@pytest.mark.asyncio
async def test_crawl_recursive_no_results_prints_and_returns(crawler, capsys):
    crawler.concurrent_processor.process_multiple_urls_concurrent = AsyncMock(return_value=[])

    await crawler.crawl_recursive(
        "https://example.com",
        "Title",
        current_depth=1,
        max_depth=3,
        base_path=".",
        log_file_path="log.txt",
    )

    out = capsys.readouterr().out
    assert "No results for: Title" in out


@pytest.mark.asyncio
async def test_crawl_recursive_recursive_calls_and_batch_processing(tmp_path, crawler, monkeypatch):
    # Track the number of AsyncWebCrawler creations (should be twice: initial + batch)
    class CountingAsyncWebCrawler(DummyAsyncWebCrawler):
        created = 0
        def __init__(self, config=None):
            CountingAsyncWebCrawler.created += 1
            super().__init__(config)

    monkeypatch.setattr(core_module, "AsyncWebCrawler", CountingAsyncWebCrawler)

    # Prepare result with links
    results = [{
        "h1_text": "H1 Title",
        "part_links": [
            {"part_number_title": "Child1", "part_number_url": "https://example.com/child1"},
            {"part_number_title": "Child2", "part_number_url": "https://example.com/child2"},
        ]
    }]

    # First call returns results, second call (batch) can return anything
    cp_mock = AsyncMock(side_effect=[results, None])
    crawler.concurrent_processor.process_multiple_urls_concurrent = cp_mock

    # Simplify config and directory name behavior
    crawler._get_browser_config = MagicMock(return_value="cfg")
    crawler._sanitize_directory_name = MagicMock(return_value="H1_Title")
    crawler.tracking_logger = MagicMock()

    # Patch the instance's crawl_recursive so that recursion uses the stub, while the initial invocation uses the original
    original_crawl_recursive = MultiLevelCrawler.crawl_recursive
    crawler.crawl_recursive = AsyncMock()

    # Invoke original method directly for the initial level
    await original_crawl_recursive(
        crawler,
        url="https://example.com",
        title="Title",
        current_depth=1,
        max_depth=3,
        base_path=str(tmp_path),
        log_file_path="log.txt",
        extract_with_llm=True,
        website_id="site",
    )

    # Recursion stub should have been called for each link
    expected_dir = os.path.join(str(tmp_path), "H1_Title")
    expected_calls = [
        call("https://example.com/child1", "Child1", 2, 3, expected_dir, "log.txt", extract_with_llm=True, website_id="site"),
        call("https://example.com/child2", "Child2", 2, 3, expected_dir, "log.txt", extract_with_llm=True, website_id="site"),
    ]
    crawler.crawl_recursive.assert_has_awaits(expected_calls, any_order=False)

    # process_multiple_urls_concurrent called twice: initial page + batch
    assert cp_mock.await_count == 2

    # Validate first call params (initial page)
    first_kwargs = cp_mock.await_args_list[0].kwargs
    assert first_kwargs["current_depth"] == 1
    assert first_kwargs["max_depth"] == 3
    assert first_kwargs["output_folder"] == str(tmp_path)
    assert first_kwargs["excel_output_dir"] == str(tmp_path)
    assert first_kwargs["extract_with_llm"] is True
    assert first_kwargs["website_id"] == "site"
    assert first_kwargs["max_concurrent"] == 5
    assert first_kwargs["log_file_name"] == "error_logs_recursive.txt"
    assert first_kwargs["tracking_logger"] == crawler.tracking_logger

    # Validate second call params (batch)
    second_kwargs = cp_mock.await_args_list[1].kwargs
    assert second_kwargs["current_depth"] == 2
    assert second_kwargs["max_depth"] == 3
    assert second_kwargs["output_folder"] == expected_dir
    assert second_kwargs["excel_output_dir"] == expected_dir
    assert second_kwargs["extract_with_llm"] is True
    assert second_kwargs["website_id"] == "site"
    assert second_kwargs["max_concurrent"] == 5

    # AsyncWebCrawler opened twice
    assert CountingAsyncWebCrawler.created == 2


@pytest.mark.asyncio
async def test_crawl_recursive_logs_error_on_initial_exception(crawler, mock_logger):
    async def boom(*args, **kwargs):
        raise Exception("init-failure")

    crawler.concurrent_processor.process_multiple_urls_concurrent = AsyncMock(side_effect=boom)

    await crawler.crawl_recursive(
        "https://example.com",
        "Title",
        current_depth=1,
        max_depth=2,
        base_path=".",
        log_file_path="errors.txt",
        extract_with_llm=False,
        website_id="site",
    )

    # Error is logged with URL and log_file_name
    mock_logger.log_error.assert_called()
    msg, = mock_logger.log_error.call_args.args
    kwargs = mock_logger.log_error.call_args.kwargs
    assert "Error crawling https://example.com at depth 1: init-failure" in msg
    assert kwargs["url"] == "https://example.com"
    assert kwargs["log_file_name"] == "errors.txt"


@pytest.mark.asyncio
async def test_crawl_recursive_logs_error_on_batch_exception(tmp_path, crawler, mock_logger):
    # 1st call returns results with links; 2nd call raises in batch processing
    results = [{
        "h1_text": "H1 Title",
        "part_links": [
            {"part_number_title": "Child", "part_number_url": "https://example.com/child"},
        ]
    }]

    async def cp_side_effect(*args, **kwargs):
        # First time: return initial results; second time: raise
        if not hasattr(cp_side_effect, "count"):
            cp_side_effect.count = 0
        cp_side_effect.count += 1
        if cp_side_effect.count == 1:
            return results
        else:
            raise Exception("batch-failure")

    crawler.concurrent_processor.process_multiple_urls_concurrent = AsyncMock(side_effect=cp_side_effect)
    crawler._get_browser_config = MagicMock(return_value="cfg")
    crawler._sanitize_directory_name = MagicMock(return_value="H1_Title")
    crawler.tracking_logger = MagicMock()

    # Prevent deep recursion
    original_crawl_recursive = MultiLevelCrawler.crawl_recursive
    crawler.crawl_recursive = AsyncMock()

    await original_crawl_recursive(
        crawler,
        url="https://example.com",
        title="Title",
        current_depth=1,
        max_depth=2,
        base_path=str(tmp_path),
        log_file_path="errors.txt",
        extract_with_llm=False,
        website_id="site",
    )

    # Should log the batch processing error at depth current_depth+1 (2)
    mock_logger.log_error.assert_called()
    found = False
    for c in mock_logger.log_error.call_args_list:
        msg = c.args[0]
        if "Error processing link batch at depth 2: batch-failure" in msg and c.kwargs.get("log_file_name") == "errors.txt":
            found = True
            break
    assert found, "Expected batch processing error log not found"


@pytest.mark.asyncio
async def test_multi_level_crawl_prints_completion_and_llm_message(tmp_path, crawler, capsys):
    output_dir = tmp_path / "out-messages"
    crawler.crawl_recursive = AsyncMock()

    await crawler.multi_level_crawl(
        "https://example.com/path",
        str(output_dir),
        max_depth=1,
        extract_with_llm=True,
    )

    out = capsys.readouterr().out
    assert "✅ Tree-like crawling completed!" in out
    assert "✅ LLM extraction and Excel saving completed during crawl!" in out