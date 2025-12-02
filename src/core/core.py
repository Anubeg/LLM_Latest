
"""
Crawler Core Module
Tree-like web crawling with H1-based directory hierarchy.
"""
import os
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import BrowserConfig
from src.core.crawler.processors import ConcurrentProcessor
from src.utils.utils import ConfigHandler, CrawlerLogger
from src.utils.tracking import TrackingLogger
import logging
# from src.services.worker.tasks import check_cancellation, progress_callback
# ============================================================================
# TREE-LIKE CRAWLER
# ============================================================================

class MultiLevelCrawler:
    """Manages tree-like crawling operations with an H1 text-based directory hierarchy.

    This class orchestrates the crawling process, starting from a given URL
    and recursively navigating through links up to a specified depth. It uses
    the H1 text of each page to create a nested directory structure for the
    output files.

    Attributes:
        config_handler: An instance of ConfigHandler for accessing configuration.
        config: The loaded configuration dictionary.
        website_config: The website-specific configuration.
        logger: An instance of CrawlerLogger for logging.
        concurrent_processor: An instance of ConcurrentProcessor for handling
            concurrent URL processing.
    """

    def __init__(self, config_handler: ConfigHandler, logger: logging.Logger = None):
        self.config_handler = config_handler
        self.config = config_handler.config
        self.website_config = config_handler.get_website_config()
        self.logger = logger or CrawlerLogger()
        # Pass full config to ConcurrentProcessor so it has access to website_id
        self.concurrent_processor = ConcurrentProcessor(self.config, self.logger)
        self.tracking_logger = None

    async def crawl_recursive(
        self,
        url: str,
        title: str,
        current_depth: int,
        max_depth: int,
        base_path: str,
        log_file_path: str,
        extract_with_llm: bool = False,
        website_id: str = 'misumi',
        cancellation_check_func=None,
        progress_callback=None,
        root_category_name: str = None
    ):
        """Recursively crawls pages and creates an H1-based nested directory structure.

        Args:
            url: The URL to crawl.
            title: The title of the page being crawled.
            current_depth: The current depth in the crawl tree.
            max_depth: The maximum depth to crawl.
            base_path: The base directory for saving output.
            log_file_path: The path to the log file.
            extract_with_llm: Whether to extract structured data using an LLM.
            website_id: The identifier of the website being crawled.
            root_category_name: The user-provided category name to be used for the root folder and Excel output.
            cancellation_check_func: Optional async function that returns True if crawl should be cancelled.
            progress_callback: Optional async function to report progress (message, type).
        """
        # Check for cancellation
        if cancellation_check_func and await cancellation_check_func():
            if progress_callback:
                await progress_callback("Crawl cancelled by user.", "cancelled")
            return

        if current_depth > max_depth:
            return

        msg = f"{'  ' * current_depth}Crawling depth {current_depth}: {title} ({url})"
        print(msg)
        if progress_callback:
            await progress_callback(msg, "info")

        # Set up browser configuration with proper Docker support
        browser_cfg = self._get_browser_config()

        # Get the H1 text from the page
        try:
            async with AsyncWebCrawler(config=browser_cfg) as crawler:
                # Check cancellation before processing
                if cancellation_check_func and await cancellation_check_func():
                    return

                results = await self.concurrent_processor.process_multiple_urls_concurrent(
                    crawler,
                    [{"title": title, "url": url}],
                    max_concurrent=5,
                    output_folder=base_path,
                    log_file_name="error_logs_recursive.txt",
                    current_depth=current_depth,
                    max_depth=max_depth,
                    extract_with_llm=extract_with_llm,
                    excel_output_dir=base_path,
                    website_id=website_id,
                    tracking_logger=self.tracking_logger,
                    root_category_name=root_category_name,
                    cancellation_check_func=None,
                    progress_callback=None
                )

                if not results:
                    msg = f"{'  ' * current_depth}No results for: {title}"
                    print(msg)
                    return

                result = results[0]

                # Get the H1 text that was used to create the directory
                h1_text = result.get("h1_text", "unknown")

                # Check cancellation before batch processing
                if cancellation_check_func and await cancellation_check_func():
                    return

                # If we're not at max depth, and the current page has links, continue crawling
                if current_depth < max_depth and result.get("part_links"):
                    # For each link, create a subdirectory under the current page's directory
                    current_page_dir = os.path.join(
                        base_path, self._sanitize_directory_name(h1_text)
                    )

                    # Collect all links into a batch for concurrent processing
                    link_batch = []
                    for link in result["part_links"]:
                        link_title = link.get("part_number_title", "unknown")
                        link_url = link.get("part_number_url", "")

                        if link_url:
                            link_batch.append({"title": link_title, "url": link_url})

                            # Process all links concurrently instead of one-by-one
                            if link_batch:
                                if progress_callback:
                                    await progress_callback(f"Processing batch of {len(link_batch)} links at depth {current_depth + 1}...", "info")
                                
                                    browser_cfg = self._get_browser_config()
            
                                    try:
                                        async with AsyncWebCrawler(config=browser_cfg) as crawler:
                                            await self.concurrent_processor.process_multiple_urls_concurrent(
                                                crawler,
                                                link_batch,
                                                max_concurrent=5,
                                                output_folder=current_page_dir,
                                                log_file_name="error_logs_recursive.txt",
                                                current_depth=current_depth + 1,
                                                max_depth=max_depth,
                                                extract_with_llm=extract_with_llm,
                                                excel_output_dir=current_page_dir,
                                                website_id=website_id,
                                                tracking_logger=self.tracking_logger,
                                                root_category_name=root_category_name,
                                                cancellation_check_func=None,
                                                progress_callback=None
                                            )
                                    except Exception as e:
                                        error_msg = f"Error processing link batch at depth {current_depth + 1}: {e}"
                                        self.logger.log_error(
                                            error_msg,
                                            log_file_name=log_file_path
                                        )
                                if progress_callback:
                                    await progress_callback(error_msg, "error")

        except Exception as e:
            error_msg = f"Error crawling {url} at depth {current_depth}: {e}"
            self.logger.log_error(
                        error_msg,
                url=url,
                        log_file_name=log_file_path
                    )
            if progress_callback:
                await progress_callback(error_msg, "error")
                return

            # After processing, retry failed URLs up to 3 times
            if self.tracking_logger:
                # The tracking file is in the main output directory (not current_page_dir)
                tracking_file_path = os.path.join(base_path, "tracking.xlsx")
                await self._retry_failed_urls(
                    crawler,
                    current_page_dir,
                    current_depth + 1,
                    max_depth,
                    extract_with_llm,
                    website_id,
                    tracking_file_path,
                    max_retries=3,
                    root_category_name=root_category_name,
                    cancellation_check_func=None,
                    progress_callback=None
                )

        except Exception as e:
            self.logger.log_error(
                f"Error crawling {url} at depth {current_depth}: {e}",
                url=url,
                log_file_name=log_file_path
            )
            return

    def _get_browser_config(self) -> BrowserConfig:
        """Gets the browser configuration from the config handler.

        Returns:
            A `BrowserConfig` object with the configured settings.
        """
        browser_cfg_data = self.config_handler.get_browser_config()

        # Use configured headless mode, default to True for stability
        headless = browser_cfg_data.get("headless", False)

        return BrowserConfig(
            headless=headless,
            user_agent_mode=browser_cfg_data.get("user_agent_mode", "random"),
            java_script_enabled=browser_cfg_data.get("java_script_enabled", True),
            viewport=browser_cfg_data.get("viewport", {"width": 1920, "height": 1080}),
        )

    def _sanitize_directory_name(self, name: str) -> str:
        """Sanitizes a string to be used as a valid directory name.

        Args:
            name: The string to sanitize.

        Returns:
            The sanitized string.
        """
        from src.utils.utils import URLUtils
        return URLUtils.sanitize_filename(name)

    async def _retry_failed_urls(self, crawler, output_folder, current_depth, max_depth, extract_with_llm, website_id, tracking_file_path, max_retries=3,cancellation_check_func=None,
        progress_callback=None, root_category_name=None):
        """Retry failed URLs from the tracking logger up to max_retries times.

        Args:
            crawler: The AsyncWebCrawler instance
            output_folder: Output directory for results
            current_depth: Current depth in the crawl tree
            max_depth: Maximum depth to crawl
            extract_with_llm: Whether to extract with LLM
            website_id: Identifier for the website
            tracking_file_path: Path to the tracking.xlsx file
            max_retries: Maximum number of retry attempts
            root_category_name: The user-provided category name to be used for the root folder and Excel output.
        """
        import pandas as pd
        import os

        if not os.path.exists(tracking_file_path):
            print("No tracking file found to retry failed URLs.")
            return

        try:
            df = pd.read_excel(tracking_file_path)

            # Get all failed URLs (both crawl failures and extraction failures)
            failed_mask = (df['Crawl Status'] == 'Failed') | (df['Crawl Status'] == 'Error') | (df['Extraction Status'] == 'Failed')
            failed_rows = df[failed_mask]

            if len(failed_rows) == 0:
                print("No failed URLs found to retry.")
                return

            print(f"🔄 Retrying {len(failed_rows)} failed URLs up to {max_retries} times...")

            # Retry each failed URL up to max_retries times
            for idx, row in failed_rows.iterrows():
                url = row['URL']
                part_number = row['Part Number']

                for attempt in range(max_retries):
                    print(f"   Attempt {attempt + 1} for URL: {url}")

                    # Use the concurrent processor to retry the URL
                    retry_results = await self.concurrent_processor.process_multiple_urls_concurrent(
                        crawler,
                        [{"title": part_number, "url": url}],
                        max_concurrent=1,  # Retry one at a time
                        output_folder=output_folder,
                        log_file_name="error_logs_recursive.txt",
                        current_depth=current_depth,
                        max_depth=max_depth,
                        extract_with_llm=extract_with_llm,
                        excel_output_dir=output_folder,
                        website_id=website_id,
                        tracking_logger=self.tracking_logger,  # This will update the tracking file
                        root_category_name=root_category_name,
                        cancellation_check_func=None,
                        progress_callback=None
                    )

                    # Check if the retry was successful by examining the results directly
                    # The ConcurrentProcessor updates the tracking file via tracking_logger during execution
                    if retry_results and len(retry_results) > 0:
                        result = retry_results[0]
                        # A successful retry would have valid content (not the error placeholder values)
                        success_indicators = (
                            result.get("cleaned_html") and len(result.get("cleaned_html", "").strip()) > 0
                        ) or result.get("saved_html") or result.get("saved_json")

                        if success_indicators:
                            print(f"   ✅ Successfully retried: {url}")
                            break  # Exit the retry loop if successful
                        elif attempt < max_retries - 1:
                            print(f"   ❌ Retry {attempt + 1} failed for {url}, trying again...")
                        else:
                            print(f"   ❌ All {max_retries} retry attempts failed for {url}")
                    else:
                        # No results returned, or exception occurred during processing
                        if attempt < max_retries - 1:
                            print(f"   ❌ Retry {attempt + 1} failed for {url}, trying again...")
                        else:
                            print(f"   ❌ All {max_retries} retry attempts failed for {url}")

        except Exception as e:
            self.logger.log_error(f"Error during retry of failed URLs: {e}", url="retry_process", log_file_name="error_logs_recursive.txt")

    async def multi_level_crawl(
        self,
        input_source: str,
        output_folder: str,
        max_depth: int = 3,
        extract_with_llm: bool = False,
        cancellation_check_func=None,
        progress_callback=None
    ):
        """Performs a tree-like crawl with an H1 text-based directory hierarchy.

        Args:
            input_source: The starting URL for the crawl.
            output_folder: The directory where results will be saved.
            max_depth: The maximum crawling depth.
            extract_with_llm: Whether to extract structured data using an LLM.
            cancellation_check_func: Optional async function that returns True if crawl should be cancelled.
            progress_callback: Optional async function to report progress.
        """
        self.logger.log_info("🚀 Starting tree-like crawling...")
        self.logger.log_info(f"📁 Output folder: {output_folder}")
        
        if progress_callback:
            await progress_callback("Starting tree-like crawling...", "info")

        # Ensure the output folder exists
        os.makedirs(output_folder, exist_ok=True)

        # NOTE: TrackingLogger is NOT created here - it will be created in subcategory folders
        # during recursive processing to avoid tracking.xlsx in the main category folder
        self.tracking_logger = None

        # Start with the initial URL
        initial_title = "Root"
        if input_source.startswith(('http://', 'https://')):
            # Extract a reasonable title from the URL if no explicit root title is provided
            import urllib.parse
            parsed = urllib.parse.urlparse(input_source)
            initial_title = os.path.basename(parsed.path) or parsed.netloc

        log_file_name = "error_logs_recursive.txt"
        log_file_path = os.path.join(output_folder, log_file_name)

        # Start recursive crawling
        website_id = self.config_handler.get_website_id()

        # Determine root category name from output folder
        # Convert underscores back to spaces for proper display in Excel
        root_category_name = os.path.basename(output_folder).replace("_", " ")
        print(f"🏷️  Root Category Name: {root_category_name}")

        await self.crawl_recursive(
            input_source,
            initial_title,
            1,  # Start at depth 1
            max_depth,
            output_folder,  # Base path is the output folder
            log_file_path,
            extract_with_llm=extract_with_llm,
            website_id=website_id,
            root_category_name=root_category_name,
            cancellation_check_func=None,
            progress_callback=None
        )

        # After completing the main crawl, retry any failed URLs up to 3 times
        print(f"\n🔄 Post-crawl check: Processing any failed URLs...")
        tracking_file_path = os.path.join(output_folder, "tracking.xlsx")
        browser_cfg = self._get_browser_config()

        async with AsyncWebCrawler(config=browser_cfg) as crawler:
            await self._retry_failed_urls(
                crawler,
                output_folder,
                max_depth,  # Use max_depth for final depth
                max_depth,
                extract_with_llm,
                website_id,
                tracking_file_path,
                max_retries=3,
                root_category_name=root_category_name,
                cancellation_check_func=None,
                progress_callback=None
        )

        # Check if cancelled
        if cancellation_check_func and await cancellation_check_func():
            print(f"\n🛑 Crawl cancelled!")
            if progress_callback:
                await progress_callback("Crawl cancelled!", "cancelled")
            return

        print(f"\n✅ Tree-like crawling completed!")
        if progress_callback:
            await progress_callback("Tree-like crawling completed!", "success")

        # Note: If extract_with_llm is enabled, extraction happens inline during crawling
        # No need for post-processing
        if extract_with_llm:
            print("\n✅ LLM extraction and Excel saving completed during crawl!")

