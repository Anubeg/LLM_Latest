"""
Pagination Processor Module
Handles pagination logic for crawling single URLs with multiple pages.
"""
import asyncio
import re
import traceback
from typing import Dict, List, Tuple
from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import CrawlerRunConfig, CacheMode
from urllib.parse import urljoin

try:
    from src.utils.utils import CrawlerLogger
    from src.core.hooks.crawl4ai_hooks import Crawl4AIHooks
except ImportError:
    from src.utils.utils import CrawlerLogger


class PaginationProcessor:
    """Handles the pagination logic for crawling a single URL with multiple pages.

    This class encapsulates the logic for clicking through "next" pages on a
    website, collecting links from each page, and returning the aggregated
    results.

    Attributes:
        config: A dictionary containing the crawler configuration.
        logger: An instance of the CrawlerLogger.
    """

    def __init__(self, config: Dict, logger: CrawlerLogger = None):
        self.config = config
        self.logger = logger or CrawlerLogger()

    def _construct_misumi_url(self, page_url: str, title: str) -> str:
        """Constructs a Misumi-specific URL when a direct href is not available.

        This is a helper method to handle cases where the URL needs to be
        constructed from a template and product data.

        Args:
            page_url: The URL of the page being crawled.
            title: The title of the product link.

        Returns:
            The constructed URL, or an empty string if it cannot be constructed.
        """
        import re
        website_config = self.config.get("website", self.config)

        # Only apply for Misumi website
        if self.config.get("website_id") != "misumi":
            return ""

        # Extract series code from URL if possible
        series_code = None
        series_code_regex = website_config.get("series_code_regex")
        if series_code_regex:
            series_match = re.search(series_code_regex, page_url)
            series_code = series_match.group(1) if series_match else None
        else:
            # If no specific regex is provided, try a default pattern
            series_match = re.search(r'/([^/]+)/$', page_url)
            series_code = series_match.group(1) if series_match else None

        # Apply URL template from config if available
        if "url_template" in website_config:
            url_template = website_config["url_template"]
            return url_template.format(series_code=series_code, title=title)

        # If no template defined, return empty string
        return ""

    async def process_single_url_pagination(
        self,
        crawler: AsyncWebCrawler,
        url: str,
        log_file_name: str,
        current_depth: int =1,
        max_depth: int =1
    ) -> Tuple[List[Dict[str, str]], str, str]:
        """Processes a single URL that may have multiple pages of results.

        This method crawls the given URL, clicks through all "next" pages,
        and collects all the specified links from each page.

        Args:
            crawler: An instance of `AsyncWebCrawler`.
            url: The starting URL to process.
            log_file_name: The name of the log file for errors.
            current_depth: The current depth in the crawl tree.
            max_depth: The maximum depth to crawl.

        Returns:
            A tuple containing:
                - A list of dictionaries, where each dictionary represents a
                  link found on the page.
                - The cleaned HTML content of the first page.
                - The H1 text of the first page.
        """
        try:
            # Access website config - support both nested and flat structures
            website_config = self.config.get("website", self.config)
            system_config = self.config.get("system", {})

            # Extract from nested structure (new format) OR flat structure (old format)
            selectors_section = website_config.get("selectors", {})
            javascript_section = website_config.get("javascript", {})
            timing_section = website_config.get("timing", {})

            # Get values - try nested first, fall back to flat keys
            CONTENT_SELECTOR = selectors_section.get("content_element") or website_config.get("content_element_selector", "a")
            NEXT_BUTTON_SELECTOR = selectors_section.get("next_button") or website_config.get("next_button_selector", "")
            INITIAL_TAB_SELECTOR = selectors_section.get("initial_tab_click") or website_config.get("initial_tab_click_selector", "")

            js_initial_click = javascript_section.get("initial_tab_click_js") or website_config.get("initial_tab_click_js", "")

            # Get timing values
            page_timeout_ms = timing_section.get("page_timeout_ms") or system_config.get("crawl4ai_page_timeout", 120000)
            wait_for_timeout_ms = timing_section.get("wait_for_timeout_ms") or system_config.get("crawl4ai_wait_for_timeout", 50000)
            scroll_delay_sec = timing_section.get("scroll_delay_sec") or website_config.get("scroll_delay_sec", 0.3)
            delay_after_initial_click = timing_section.get("delay_after_initial_click") or website_config.get("delay_after_initial_click", 10.0)

            # Use a session ID for pagination consistency within the same URL
            all_links: List[Dict[str, str]] = []
            page_num = 1
            has_next_page = True
            current_url = url
            cleaned_html: str = ""
            h1_text: str = "Unknown"  # Initialize h1_text with default value

            while has_next_page:
                run_cfg = CrawlerRunConfig(
                    url=current_url,
                    cache_mode=CacheMode.BYPASS,
                    page_timeout=page_timeout_ms,
                    # wait_for=CONTENT_SELECTOR,
                    wait_for_timeout=wait_for_timeout_ms,
                    scan_full_page=True,
                    scroll_delay=scroll_delay_sec,
                    simulate_user=True,
                    verbose=False,
                )

                if page_num == 1:
                    run_cfg.js_code = [js_initial_click]
                    run_cfg.delay_before_return_html = delay_after_initial_click

                print(f"     -> Scraping Page {page_num} for {current_url}...")

                # Set the before_retrieve_html hook before each crawl
                # crawler.crawler_strategy.set_hook("before_retrieve_html", Crawl4AIHooks.capture_current_url)
                crawler.crawler_strategy.set_hook("before_retrieve_html", Crawl4AIHooks.before_retrieve_html)

                try:
                    result = await asyncio.wait_for(
                        crawler.arun(url=current_url, config=run_cfg),
                        timeout=1200  # 2 minute timeout
                    )
                except asyncio.TimeoutError:
                    error_msg = f"Crawl timeout for {current_url} on page {page_num} (exceeded 120s)"
                    print(f"❌ {error_msg}")
                    self.logger.log_error(error_msg, url=current_url, log_file_name=log_file_name)
                    break
                except Exception as e:
                    error_trace = traceback.format_exc()
                    print(f"❌ Exception in crawler.arun: {str(e)}")
                    print(f"Full traceback:\n{error_trace}")
                    self.logger.log_error(
                        f"Error during crawler.arun for {current_url} on page {page_num}:\n{error_trace}",
                        url=current_url,
                        log_file_name=log_file_name
                    )
                    break

                if not result.success:
                    print(f"❌ Failed to crawl {current_url} on page {page_num}: {result.error_message}")
                    self.logger.log_error(
                        f"Crawl failed for {current_url} on page {page_num}: {result.error_message}",
                        url=current_url,
                        log_file_name=log_file_name
                    )
                    break

                # After the first page (where initial JS click happens),
                # update current_url to the actual URL returned by the browser after JavaScript execution
                if page_num == 1:
                    actual_result_url = result.url  # Default fallback
                    
                    # MISUMI-SPECIFIC: Extract URL from meta tag injected by hook
                    # (Other websites just use result.url directly)
                    if self.config.get("website_id") == "misumi":
                        try:
                            soup_temp = BeautifulSoup(result.html or "", "html.parser")
                            meta_tag = soup_temp.find("meta", {"name": "actual-crawled-url"})
                            
                            if meta_tag and meta_tag.get("content"):
                                actual_result_url = meta_tag.get("content")
                                print(f"     -> [MISUMI] Extracted URL from hook meta tag: {actual_result_url}")
                            else:
                                print(f"     -> [MISUMI] Meta tag not found, using result.url")
                        except Exception as e:
                            print(f"     -> [ERROR] Could not extract meta tag: {e}")
                        
                        print(f"     -> [DEBUG] result.url: {result.url}")
                        print(f"     -> [DEBUG] Using URL: {actual_result_url}")
                    
                    if actual_result_url != current_url:
                        print(f"     -> URL updated by JavaScript/crawler: {current_url} -> {actual_result_url}")
                        current_url = actual_result_url
                    cleaned_html = result.cleaned_html or ""

                soup = BeautifulSoup(result.html or "", "html.parser")
                current_page_links = 0
                if page_num == 1:
                    h1_element = soup.find("h1")
                    h1_text = h1_element.get_text().strip() if h1_element else "Unknown"

                # Extract base URL for converting relative URLs to absolute
                from urllib.parse import urljoin, urlparse, urlunparse, parse_qs, urlencode
                # Get the base URL (scheme + netloc) from the current crawled page
                parsed_url = urlparse(result.url)
                base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

                for a in soup.select(CONTENT_SELECTOR):
                    title = a.text.strip()
                    href = a.get("href", "").strip()

                    if not title:
                        continue

                    constructed_url = ""
                    if (self.config.get("website_id")=="misumi" and current_depth == max_depth -1 and not href):
                        constructed_url = self._construct_misumi_url(url, title)
                    # Convert relative URL to absolute URL, especially important for MISUMI
                    absolute_href = urljoin(base_url, href) if href else ""

                    all_links.append({
                        "part_number_title": title,
                        "part_number_url": absolute_href if href else constructed_url
                    })
                    current_page_links += 1

                next_button = soup.select_one(NEXT_BUTTON_SELECTOR)
                next_button_href = next_button.get("href") if next_button else None

                if next_button_href and next_button_href.strip() != "" and "javascript:void(0)" not in next_button_href:
                    # Merge current URL parameters with next button parameters
                    # 1. Parse current URL query parameters
                    current_parsed = urlparse(current_url)
                    current_qs = parse_qs(current_parsed.query)

                    # 2. Parse next button query parameters
                    next_qs = parse_qs(urlparse(next_button_href).query)

                    # 3. Update current parameters with new ones (e.g. Page=2 overrides Page=1)
                    current_qs.update(next_qs)

                    # 4. Reconstruct URL
                    new_query = urlencode(current_qs, doseq=True)
                    current_url = urlunparse(current_parsed._replace(query=new_query))
                    page_num += 1
                    print(f"     -> Next page found. Navigating to: {current_url}")
                else:
                    has_next_page = False
                    print("     -> No more pages found. Ending pagination.")

            return all_links, cleaned_html, h1_text

        except Exception as e:
            error_msg = f"Critical error in process_single_url_pagination:\n{traceback.format_exc()}. Error: {e}"
            print(f"\n🔴 {error_msg}")
            self.logger.log_error(
                error_msg,
                url=url,
                log_file_name=log_file_name
            )
            return [], "", ""
