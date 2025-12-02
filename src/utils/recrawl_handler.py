"""
Recrawl Handler Module
Handles identifying and reprocessing failed URLs from tracking.xlsx.
"""
import pandas as pd
from typing import List, Dict, Tuple
from urllib.parse import urlparse, urljoin
import os
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import CrawlerRunConfig, CacheMode
import asyncio
from bs4 import BeautifulSoup
from crawl.processors.pagination import PaginationProcessor
from utils.utils import CrawlerLogger, URLUtils, FileHandler
from excel_output.tracking import TrackingLogger


class RecrawlHandler:
    """Handles the identification and reprocessing of failed crawl URLs."""

    def __init__(self, tracking_file_path: str, base_output_dir: str = "results", max_retries: int = 3):
        """
        Args:
            tracking_file_path: Path to the tracking.xlsx file
            base_output_dir: Base directory where results are saved
            max_retries: Maximum number of retry attempts (default: 3)
        """
        self.tracking_file_path = tracking_file_path
        self.base_output_dir = base_output_dir
        self.max_retries = max_retries

    def get_failed_urls(self, crawl_status_filter: List[str] = None, extraction_status_filter: List[str] = None) -> List[Dict]:
        """
        Get all failed URLs from the tracking file.

        Args:
            crawl_status_filter: List of crawl statuses to filter (e.g., ['Failed', 'Error'])
            extraction_status_filter: List of extraction statuses to filter (e.g., ['Failed', 'Skipped'])

        Returns:
            List of dictionaries containing failed URLs and related information
        """
        if crawl_status_filter is None:
            crawl_status_filter = ['Failed', 'Error']
        if extraction_status_filter is None:
            extraction_status_filter = ['Failed', 'Skipped', 'N/A']

        try:
            df = pd.read_excel(self.tracking_file_path)
            
            # Filter for failed crawl URLs
            failed_condition = df['Crawl Status'].isin(crawl_status_filter)
            failed_crawl_urls = df[failed_condition][['URL', 'Part Number', 'Crawl Log', 'Timestamp']].dropna(subset=['URL']).to_dict('records')
            
            # Filter for extraction issues (excluding N/A which means extraction wasn't attempted)
            extraction_failed_condition = df['Extraction Status'].isin(extraction_status_filter) & (df['Extraction Status'] != 'N/A')
            extraction_failed_urls = df[extraction_failed_condition][['URL', 'Part Number', 'Extraction Log', 'Timestamp']].dropna(subset=['URL']).to_dict('records')
            
            # Combine and remove duplicates based on URL, keeping track of which type of failure
            all_failed = {}
            for record in failed_crawl_urls:
                url = record['URL']
                if url not in all_failed:
                    record['Failure_Type'] = 'Crawl'
                    all_failed[url] = record
                else:
                    # If already exists, mark as both crawl and extraction failure
                    all_failed[url]['Failure_Type'] = 'Both'
            
            for record in extraction_failed_urls:
                url = record['URL']
                if url not in all_failed:
                    record['Failure_Type'] = 'Extraction'
                    all_failed[url] = record
                else:
                    # If already exists as crawl issue, mark as both
                    all_failed[url]['Failure_Type'] = 'Both'
            
            return list(all_failed.values())
            
        except Exception as e:
            print(f"❌ Error reading tracking file {self.tracking_file_path}: {e}")
            return []

    def get_failed_urls_by_category(self, crawl_status_filter: List[str] = None, extraction_status_filter: List[str] = None) -> Dict[str, List[Dict]]:
        """
        Get failed URLs grouped by domain/category for batch processing.

        Args:
            crawl_status_filter: List of crawl statuses to filter
            extraction_status_filter: List of extraction statuses to filter

        Returns:
            Dictionary mapping domain/category to list of failed URLs
        """
        failed_urls = self.get_failed_urls(crawl_status_filter, extraction_status_filter)
        
        grouped_urls = {}
        for record in failed_urls:
            url = record['URL']
            try:
                # Extract domain to group by website
                parsed_url = urlparse(url)
                domain = f"{parsed_url.scheme}://{parsed_url.netloc}"
                
                if domain not in grouped_urls:
                    grouped_urls[domain] = []
                grouped_urls[domain].append(record)
            except:
                # If URL parsing fails, use the full URL as key
                if url not in grouped_urls:
                    grouped_urls[url] = []
                grouped_urls[url].append(record)
        
        return grouped_urls

    def mark_urls_as_processing(self, urls: List[str], comment: str = "Reprocessing"):
        """
        Mark specific URLs as being processed in the tracking file to avoid duplicate processing.

        Args:
            urls: List of URLs to mark
            comment: Comment to add
        """
        try:
            df = pd.read_excel(self.tracking_file_path)
            
            # Update status for specified URLs
            for url in urls:
                mask = df['URL'] == url
                if mask.any():
                    df.loc[mask, 'Crawl Status'] = 'Processing'
                    df.loc[mask, 'Crawl Log'] = df.loc[mask, 'Crawl Log'].fillna('') + f" [Recrawl: {comment}]"
            
            # Save the updated tracking file
            df.to_excel(self.tracking_file_path, index=False)
            print(f"✅ Marked {len(urls)} URLs as Processing in tracking file")
            
        except Exception as e:
            print(f"❌ Error updating tracking file: {e}")

    def mark_urls_as_completed(self, urls: List[str], success: bool = True, comment: str = ""):
        """
        Mark specific URLs as completed in the tracking file.

        Args:
            urls: List of URLs to mark
            success: Whether the recrawl was successful
            comment: Additional comment
        """
        try:
            df = pd.read_excel(self.tracking_file_path)
            
            status = "Success" if success else "Failed"
            log_msg = f"Recrawl {status}: {comment}" if comment else f"Recrawl {status}"
            
            # Update status for specified URLs
            for url in urls:
                mask = df['URL'] == url
                if mask.any():
                    if success:
                        df.loc[mask, 'Crawl Status'] = status
                        df.loc[mask, 'Crawl Log'] = df.loc[mask, 'Crawl Log'].fillna('') + f" [Recrawl completed: {comment}]"
                    else:
                        df.loc[mask, 'Crawl Log'] = df.loc[mask, 'Crawl Log'].fillna('') + f" [Recrawl: {log_msg}]"
            
            # Save the updated tracking file
            df.to_excel(self.tracking_file_path, index=False)
            print(f"✅ Updated {len(urls)} URLs in tracking file with status: {status}")
            
        except Exception as e:
            print(f"❌ Error updating tracking file: {e}")

    async def recrawl_single_url_with_retry(self, url: str, config: Dict, output_folder: str, part_number: str = None) -> Tuple[bool, int]:
        """
        Recrawl a single URL with retry logic (up to max_retries attempts).

        Args:
            url: The URL to recrawl
            config: Crawler configuration
            output_folder: Output directory
            part_number: Part number for tracking
            
        Returns:
            Tuple of (success status, number of attempts made)
        """
        for attempt in range(1, self.max_retries + 1):
            print(f"   🔄 Attempt {attempt}/{self.max_retries} for: {url}")
            
            try:
                success = await self.recrawl_single_url(url, config, output_folder)
                
                if success:
                    print(f"   ✅ Successfully recrawled on attempt {attempt}: {url}")
                    self._update_retry_status(url, attempt, success=True, part_number=part_number)
                    return True, attempt
                else:
                    print(f"   ❌ Attempt {attempt} failed for: {url}")
                    self._update_retry_status(url, attempt, success=False, part_number=part_number)
                    
                    # Wait before retrying (exponential backoff)
                    if attempt < self.max_retries:
                        wait_time = 2 ** attempt  # Exponential backoff: 2, 4, 8 seconds
                        print(f"   ⏳ Waiting {wait_time} seconds before retry...")
                        await asyncio.sleep(wait_time)
                        
            except Exception as e:
                print(f"   ❌ Exception on attempt {attempt} for {url}: {e}")
                self._update_retry_status(url, attempt, success=False, error_msg=str(e), part_number=part_number)
                
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt
                    print(f"   ⏳ Waiting {wait_time} seconds before retry...")
                    await asyncio.sleep(wait_time)
        
        print(f"   ❌ All {self.max_retries} attempts failed for: {url}")
        return False, self.max_retries

    def _update_retry_status(self, url: str, attempt: int, success: bool, error_msg: str = "", part_number: str = None):
        """
        Update the tracking file with retry attempt information.
        
        Args:
            url: The URL being retried
            attempt: Current attempt number
            success: Whether the attempt was successful
            error_msg: Error message if failed
            part_number: Part number for tracking
        """
        try:
            df = pd.read_excel(self.tracking_file_path)
            
            mask = df['URL'] == url
            if mask.any():
                if success:
                    df.loc[mask, 'Crawl Status'] = 'Success'
                    df.loc[mask, 'Crawl Log'] = df.loc[mask, 'Crawl Log'].fillna('') + f" [Recrawl Success on attempt {attempt}]"
                else:
                    status = 'Failed' if attempt >= self.max_retries else 'Retrying'
                    df.loc[mask, 'Crawl Status'] = status
                    log_msg = f" [Attempt {attempt}/{self.max_retries} failed"
                    if error_msg:
                        log_msg += f": {error_msg[:100]}"  # Limit error message length
                    log_msg += "]"
                    df.loc[mask, 'Crawl Log'] = df.loc[mask, 'Crawl Log'].fillna('') + log_msg
            
            df.to_excel(self.tracking_file_path, index=False)
            
        except Exception as e:
            print(f"❌ Error updating retry status for {url}: {e}")

    async def recrawl_single_url(self, url: str, config: Dict, output_folder: str) -> bool:
        """
        Recrawl a single URL with the given configuration.

        Args:
            url: The URL to recrawl
            config: Crawler configuration
            output_folder: Output directory
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Set up browser configuration
            from crawl4ai.async_configs import BrowserConfig
            browser_cfg_data = config.get('browser', config.get('website', config))
            
            headless = browser_cfg_data.get("headless", True)
            browser_cfg = BrowserConfig(
                headless=headless,
                user_agent_mode=browser_cfg_data.get("user_agent_mode", "random"),
                java_script_enabled=browser_cfg_data.get("java_script_enabled", True),
                viewport=browser_cfg_data.get("viewport", {"width": 1920, "height": 1080}),
            )
            
            # Get timing values
            website_config = config.get("website", config)
            system_config = config.get("system", {})
            timing_section = website_config.get("selectors", {})
            
            page_timeout_ms = timing_section.get("page_timeout_ms") or system_config.get("crawl4ai_page_timeout", 120000)
            wait_for_timeout_ms = timing_section.get("wait_for_timeout_ms") or system_config.get("crawl4ai_wait_for_timeout", 50000)
            scroll_delay_sec = timing_section.get("scroll_delay_sec") or website_config.get("scroll_delay_sec", 0.3)
            
            # Run the crawler
            async with AsyncWebCrawler(config=browser_cfg) as crawler:
                run_cfg = CrawlerRunConfig(
                    url=url,
                    cache_mode=CacheMode.BYPASS,
                    page_timeout=page_timeout_ms,
                    wait_for="body",  # Generic selector
                    wait_for_timeout=wait_for_timeout_ms,
                    scan_full_page=True,
                    scroll_delay=scroll_delay_sec,
                    simulate_user=True,
                    verbose=False,
                )
                
                result = await crawler.arun(url=url, config=run_cfg)
                
                if not result.success:
                    print(f"❌ Failed to recrawl {url}: {result.error_message}")
                    return False
                
                # Extract the title (H1) to create proper folder structure
                soup = BeautifulSoup(result.html or "", "html.parser")
                h1_element = soup.find("h1")
                h1_text = h1_element.get_text().strip() if h1_element else "unknown"
                
                # Create directory structure based on H1 text
                page_directory = os.path.join(output_folder, URLUtils.sanitize_filename(h1_text))
                html_output_folder_nested = os.path.join(page_directory, "cleaned_html")
                
                # Save cleaned HTML
                if result.cleaned_html:
                    safe_title = URLUtils.sanitize_filename(h1_text)
                    os.makedirs(html_output_folder_nested, exist_ok=True)
                    html_output_file = os.path.join(html_output_folder_nested, f"{safe_title}.html")
                    FileHandler.save_html(result.cleaned_html, html_output_file)
                    print(f"   ✅ Saved cleaned HTML → {html_output_file}")
                    
                    # Save the extracted data if needed
                    json_output_file = os.path.join(page_directory, f"{safe_title}.json")
                    os.makedirs(os.path.dirname(json_output_file), exist_ok=True)
                    
                    # Extract links if available
                    selectors_section = website_config.get("selectors", {})
                    CONTENT_SELECTOR = selectors_section.get("content_element") or website_config.get("content_element_selector", "a")
                    
                    links = []
                    for a in soup.select(CONTENT_SELECTOR):
                        title = a.text.strip()
                        href = a.get("href", "").strip()
                        if title and href:
                            absolute_href = urljoin(f"{urlparse(url).scheme}://{urlparse(url).netloc}", href)
                            links.append({
                                "part_number_title": title,
                                "part_number_url": absolute_href
                            })
                    
                    FileHandler.save_json(links, json_output_file)
                    print(f"   ✅ Saved {len(links)} part numbers → {json_output_file}")
                
                return True
                
        except Exception as e:
            print(f"❌ Error during recrawl of {url}: {e}")
            return False

    async def recrawl_failed_urls(self, config: Dict, max_concurrent: int = 3) -> Dict[str, int]:
        """
        Recrawl all failed URLs identified in the tracking file with retry logic.

        Args:
            config: Crawler configuration to use for recrawling
            max_concurrent: Maximum number of concurrent recrawls

        Returns:
            Dictionary with counts of successful and failed recrawls, plus total attempts
        """
        failed_urls = self.get_failed_urls()
        
        if not failed_urls:
            print("✅ No failed URLs found in tracking file.")
            return {"successful": 0, "failed": 0, "total_attempts": 0}
        
        print(f"🔄 Found {len(failed_urls)} failed URLs to recrawl...")
        print(f"📋 Each URL will be attempted up to {self.max_retries} times")
        
        # Group URLs by their parent directory based on the original crawl structure
        results_dir = os.path.dirname(self.tracking_file_path)
        
        # Mark URLs as being processed
        self.mark_urls_as_processing([url['URL'] for url in failed_urls], "Batch recrawl with retry started")
        
        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def recrawl_with_semaphore(url_info):
            async with semaphore:
                url = url_info['URL']
                part_number = url_info.get('Part Number', 'Unknown')
                print(f"\n   → Recrawling: {url}")
                
                # Use the retry mechanism
                success, attempts = await self.recrawl_single_url_with_retry(
                    url, config, results_dir, part_number
                )
                
                return {"success": success, "attempts": attempts}

        # Process URLs concurrently
        tasks = [recrawl_with_semaphore(url_info) for url_info in failed_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Count results
        successful = 0
        failed = 0
        total_attempts = 0
        
        for result in results:
            if isinstance(result, dict):
                if result["success"]:
                    successful += 1
                else:
                    failed += 1
                total_attempts += result["attempts"]
            else:
                # Exception occurred
                failed += 1
                total_attempts += self.max_retries
        
        print(f"\n{'='*60}")
        print(f"✅ Recrawl completed:")
        print(f"   • Successful: {successful}/{len(failed_urls)}")
        print(f"   • Failed: {failed}/{len(failed_urls)}")
        print(f"   • Total attempts made: {total_attempts}")
        print(f"   • Average attempts per URL: {total_attempts/len(failed_urls):.1f}")
        print(f"{'='*60}\n")
        
        return {"successful": successful, "failed": failed, "total_attempts": total_attempts}