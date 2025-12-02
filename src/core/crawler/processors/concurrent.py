"""
Concurrent Processor Module
Handles concurrent processing of multiple URLs.
"""
import asyncio
import os
from typing import Dict, Any, List
from crawl4ai import AsyncWebCrawler

from src.utils.utils import CrawlerLogger, URLUtils, FileHandler
from .pagination import PaginationProcessor
from src.utils.tracking import TrackingLogger
from src.core.hooks.crawl4ai_hooks import Crawl4AIHooks


class ConcurrentProcessor:
    """Handles the concurrent processing of multiple URLs.

    This class uses a semaphore to limit the number of concurrent requests.
    It orchestrates the crawling of each URL, including pagination, data extraction,
    and saving the results to files.

    Attributes:
        config: A dictionary containing the crawler configuration.
        logger: An instance of the CrawlerLogger.
        pagination_processor: An instance of the PaginationProcessor.
    """

    def __init__(self, config: Dict, logger: CrawlerLogger = None):
        self.config = config
        self.logger = logger or CrawlerLogger()
        self.pagination_processor = PaginationProcessor(config, self.logger)

    async def process_multiple_urls_concurrent(
        self,
        crawler: AsyncWebCrawler,
        rows: List[Dict[str, str]],
        max_concurrent: int = 5,
        output_folder: str = None,
        log_file_name: str = "error_logs.txt",
        current_depth: int = 1,
        max_depth: int = 1,
        extract_with_llm: bool = False,
        excel_output_dir: str = None,
        website_id: str = 'misumi',
        tracking_logger: 'TrackingLogger' = None,
        root_category_name: str = None, 
        cancellation_check_func=None,
        progress_callback=None
    ) -> List[Dict[str, Any]]:
        """Processes multiple URLs concurrently and saves the results.

        This method uses a semaphore to limit concurrency. For each URL, it
        spawns a task that handles pagination, data extraction (if enabled),
        and saving the cleaned HTML and extracted data to files.

        Args:
            crawler: An instance of `AsyncWebCrawler`.
            rows: A list of dictionaries, where each dictionary represents a URL
                to process and must contain 'title' and 'url' keys.
            max_concurrent: The maximum number of concurrent requests.
            output_folder: The base directory where results will be saved.
            log_file_name: The name of the log file for errors.
            current_depth: The current depth in the crawl tree.
            max_depth: The maximum depth to crawl.
            extract_with_llm: If True, extract structured data using an LLM.
            excel_output_dir: The directory where Excel files will be saved.
            website_id: The identifier for the website being crawled.
            tracking_logger: A shared TrackingLogger instance for centralized tracking.
            root_category_name: The user-provided category name to be used for the root folder and Excel output.

        Returns:
            A list of dictionaries, where each dictionary contains the results
            of processing a single URL.
        """
        if cancellation_check_func and await cancellation_check_func():
            return []
        results = []
        semaphore = asyncio.Semaphore(max_concurrent)
        tasks = []
        
        async def sem_task(url_data: Dict[str, str]) -> Dict[str, Any] | None:
            # Check cancellation before acquiring semaphore
            if cancellation_check_func and await cancellation_check_func():
                return None

            async with semaphore:
                # Check cancellation again after acquiring semaphore
                if cancellation_check_func and await cancellation_check_func():
                    return None
                
                url = url_data['url']
                title = url_data.get('title', 'unknown')
                
                if progress_callback:
                    await progress_callback(f"Processing: {url}", "info")
                
                return await self.process_single_url(
                    crawler,
                    url,
                    title,
                    output_folder,
                    log_file_name,
                    current_depth,
                    max_depth,
                    extract_with_llm,
                    excel_output_dir,
                    website_id,
                    tracking_logger,
                    progress_callback
                )

        for url_data in rows:
            tasks.append(sem_task(url_data))
        # Construct full log file path in output_folder
        log_file_path = os.path.join(output_folder, log_file_name) if output_folder else log_file_name

        # Initialize TrackingLogger at root level (depth 1) with user-provided category name
        # Tracking file is created as {root_category_name}_tracking.xlsx in the root folder
        if tracking_logger is None and output_folder and current_depth == 1 and root_category_name:
            tracking_filename = f"{root_category_name}_tracking.xlsx"
            tracking_logger = TrackingLogger(output_folder, file_name=tracking_filename)
            print(f"📊 Created tracking file: {tracking_filename}")

        # Determine if this is Misumi website
        is_misumi = self.config.get("website_id", "").lower() == "misumi"
        
        # For Misumi at FINAL depth: Call product_specification FIRST to extract images before LLM processing
        # This ensures image data is available when we do LLM extraction
        if is_misumi and current_depth == max_depth and len(rows) > 0:
            print(f"\n📄 Pre-crawling product_specification to extract images for: {os.path.basename(output_folder)}")
            await self.crawl_product_specification_misumi(
                crawler, rows[0], output_folder, log_file_path, wait_for_timeout_ms=50000
            )
        
        # Track product_specification for each subcategory folder (intermediate depths)
        subcategory_folders_for_spec = []  # List of folders that need product_specification

        async def process_with_semaphore(row):
            async with semaphore:
                title = row["title"]
                url = row["url"]

                # Process and get results
                crawl_status = "Success"
                crawl_log = ""
                extract_status = "Skipped"
                extract_log = ""

                try:
                    part_links, cleaned_html, h1_text = await self.pagination_processor.process_single_url_pagination(
                        crawler, url, log_file_path, current_depth , max_depth
                    )
                except Exception as e:
                    crawl_status = "Failed"
                    crawl_log = str(e)
                    part_links = []
                    cleaned_html = ""
                    h1_text = "unknown"
                    self.logger.log_error(f"Pagination failed for {url}: {e}", url=url, log_file_name=log_file_path)

                    # Log to tracking sheet even if it fails early
                    if tracking_logger and current_depth == max_depth:
                        tracking_logger.log_status(
                            part_number=title,
                            url=url,
                            crawl_status=crawl_status,
                            crawl_log=crawl_log,
                            extraction_status="Skipped",
                            extraction_log="Crawl failed, extraction skipped"
                        )

                saved_json = False
                saved_html = False

                # Determine if we're at the final depth
                should_save_html = (current_depth == max_depth)

                if should_save_html:
                    # At final depth: save directly to output_folder with cleaned_html subdirectory
                    # Use the title parameter (e.g., KTH4, KTH5) as the filename
                    safe_title = URLUtils.sanitize_filename(title)
                    page_directory = output_folder  # Use output_folder directly for extracted JSON
                    html_output_folder_nested = os.path.join(output_folder, "cleaned_html")
                    json_output_file = os.path.join(output_folder, f"{safe_title}.json")
                    html_output_file = os.path.join(html_output_folder_nested, f"{safe_title}.html")
                else:
                    # At intermediate depths: create subdirectory with H1 text for next level
                    safe_title = URLUtils.sanitize_filename(h1_text if h1_text != "unknown" else title)
                    
                    # Check if h1_text matches the output folder basename to avoid duplicate folders
                    output_folder_basename = os.path.basename(output_folder.rstrip(os.sep))
                    if safe_title == output_folder_basename:
                        # If h1_text matches the folder name, don't create a subdirectory
                        page_directory = output_folder
                    else:
                        # Create subdirectory with h1_text
                        page_directory = os.path.join(output_folder, safe_title)
                    
                    html_output_folder_nested = os.path.join(page_directory, "cleaned_html")
                    json_output_file = os.path.join(page_directory, f"{safe_title}.json")
                    html_output_file = os.path.join(html_output_folder_nested, f"{safe_title}.html")
                    
                    # For Misumi at intermediate depth (where subcategories are created):
                    # Track subcategory folder for product_specification crawl
                    # Only do this when we actually created a new subdirectory (different h1_text)
                    if is_misumi and page_directory != output_folder and current_depth < max_depth:
                        subcategory_folders_for_spec.append(page_directory)

                if output_folder:  # Only need output_folder, not html_output_folder (now calculated)
                    print(f"   --> Saving results for: {title}")

                    if cleaned_html and should_save_html:
                        try:
                            # Extract only <main> content for NSK website
                            extract_main = self.config.get('website_id', '').lower() == 'nsk'
                            # Only create cleaned_html directory when actually saving HTML
                            os.makedirs(html_output_folder_nested, exist_ok=True)
                            FileHandler.save_html(cleaned_html, html_output_file, extract_main=extract_main)
                            print(f"   ✅ Saved cleaned HTML → {html_output_file}")
                            saved_html = True
                        except Exception:
                            self.logger.log_error(
                                f"Error writing HTML file for {title}",
                                url=url,
                                log_file_name=log_file_path
                            )

                    # Always save JSON (even if empty list), and HTML only if it's the final depth
                    try:
                        os.makedirs(os.path.dirname(json_output_file), exist_ok=True)
                        # Save part_links if not empty, otherwise save empty list with metadata
                        if part_links:
                            FileHandler.save_json(part_links, json_output_file)
                            print(f"   ✅ Saved {len(part_links)} part numbers → {json_output_file}")
                        else:
                            # Save empty array even if no links found
                            FileHandler.save_json([], json_output_file)
                            print(f"   ℹ️  Saved (no part numbers found) → {json_output_file}")
                        saved_json = True
                    except Exception:
                        self.logger.log_error(
                            f"Error writing JSON file for {title}",
                            url=url,
                                log_file_name=log_file_path
                        )

                    # If LLM extraction is enabled and we have HTML, extract and save immediately
                    if extract_with_llm and cleaned_html and should_save_html:
                        try:
                            try:
                                from src.core.extraction.extractor import extract_structured_data
                            except ImportError:
                                from src.core.extraction.extractor import extract_structured_data
                            # For NSK, extract only <main> content before sending to LLM (reduces token usage)
                            html_for_llm = cleaned_html
                            extraction_website_id = website_id  # Use local copy to avoid modifying parameter
                            if self.config.get('website_id', '').lower() == 'nsk':
                                html_for_llm = FileHandler.extract_main_content(cleaned_html)

                            # For Misumi USA, check if image data is available and incorporate it into the extraction
                            if self.config.get('website_id', '').lower() == 'misumi':
                                # Check if we have image data for this folder in our storage
                                current_folder_name = os.path.basename(output_folder)
                                if hasattr(self, '_image_data_storage') and current_folder_name in self._image_data_storage:
                                    image_data = self._image_data_storage[current_folder_name]
                                    if image_data.get('image_alt') or image_data.get('image_pass'):
                                        # Update extraction_website_id to 'misumi_usa' to use the correct configuration
                                        extraction_website_id = 'misumi_usa'
                                        print(f"   🖼️  Found image data with {len(image_data.get('image_alt', []))} entries for LLM processing")

                            print(f"   🔄 Extracting with LLM: {safe_title}")
                            extract_status = "Attempting"
                            extracted_data = extract_structured_data(html_for_llm, website=extraction_website_id)

                            if extracted_data:
                                extract_status = "Success"
                                
                                # INJECT category_name_original from user input (root_category_name)
                                # This is provided by the user as the full breadcrumb path
                                if root_category_name:
                                    if 'Category' not in extracted_data:
                                        extracted_data['Category'] = {}
                                    extracted_data['Category']['category_name_original'] = root_category_name
                                    print(f"   📂 Injected category_name_original: {root_category_name}")

                                # CRITICAL: Inject stored image data for Misumi (from pad_b15 extraction)
                                if self.config.get('website_id', '').lower() == 'misumi':
                                    current_folder_name = os.path.basename(output_folder)
                                    print(f"   🔍 DEBUG: Looking for images with key: '{current_folder_name}'")
                                    print(f"   🔍 DEBUG: Has _image_data_storage: {hasattr(self, '_image_data_storage')}")
                                    if hasattr(self, '_image_data_storage'):
                                        print(f"   🔍 DEBUG: Available keys in storage: {list(self._image_data_storage.keys())}")
                                        if current_folder_name in self._image_data_storage:
                                            image_data = self._image_data_storage[current_folder_name]
                                            print(f"   🔍 DEBUG: Found image data - alt: {len(image_data.get('image_alt', []))}, pass: {len(image_data.get('image_pass', []))}")
                                            if image_data.get('image_alt') or image_data.get('image_pass'):
                                                if 'Image' not in extracted_data:
                                                    extracted_data['Image'] = {}
                                                extracted_data['Image']['image_alt'] = image_data.get('image_alt', [])
                                                extracted_data['Image']['image_pass'] = image_data.get('image_pass', [])
                                                print(f"   🖼️  Injected {len(image_data.get('image_alt', []))} images from pad_b15 into extracted_data")
                                            else:
                                                print(f"   ⚠️  Image data found but arrays are empty")
                                        else:
                                            print(f"   ⚠️  Key '{current_folder_name}' not found in _image_data_storage")
                                    else:
                                        print(f"   ⚠️  _image_data_storage not initialized yet (product_specification may not have run)")

                                # Save extracted JSON to extracted_data subfolder
                                extracted_data_folder = os.path.join(page_directory, "extracted_data")
                                os.makedirs(extracted_data_folder, exist_ok=True)
                                extracted_json_file = os.path.join(extracted_data_folder, f"{safe_title}_extracted.json")
                                FileHandler.save_json(extracted_data, extracted_json_file)
                                print(f"   ✅ Saved extracted data → {extracted_json_file}")

                                # Save to Excel immediately if excel_output_dir is provided
                                if excel_output_dir:
                                    try:
                                        try:
                                            from src.utils.excel_writer import flatten_extracted_data_to_excel
                                        except ImportError:
                                            from src.utils.excel_writer import flatten_extracted_data_to_excel

                                        # Determine category folder and Excel path
                                        # output_folder is like: crawled_results/Nut
                                        # We want Excel at: crawled_results/Nut/Nut.xlsx
                                        category_name_folder = os.path.basename(output_folder)
                                        category_excel_path = os.path.join(output_folder, f"{category_name_folder}.xlsx")

                                        # Add metadata for tracking
                                        extracted_data['_product'] = safe_title

                                        excel_result = flatten_extracted_data_to_excel([extracted_data], category_excel_path, product_series=safe_title)
                                        
                                        # Handle validation results
                                        if isinstance(excel_result, dict):
                                            if excel_result.get('validation_failed'):
                                                empty_fields = excel_result.get('empty_fields', [])
                                                extract_status = "Failed"
                                                extract_log = f"Missing required fields: {', '.join(empty_fields)}"
                                                print(f"   ❌ Validation failed - missing: {', '.join(empty_fields)}")
                                            elif excel_result.get('success'):
                                                print(f"   ✅ Added to Excel → {category_excel_path}")
                                            else:
                                                extract_status = "Failed"
                                                extract_log = excel_result.get('error', 'Unknown Excel error')
                                        elif excel_result:  # Legacy boolean return
                                            print(f"   ✅ Added to Excel → {category_excel_path}")
                                    except Exception as e:
                                        self.logger.log_error(
                                            f"Error saving to Excel for {safe_title}: {e}",
                                            url=url,
                                            log_file_name=log_file_path
                                        )
                            else:
                                print(f"   ⚠️  LLM extraction failed for {safe_title} - skipping")
                                extract_status = "Failed"
                                extract_log = "LLM returned no data"
                        except Exception as e:
                            self.logger.log_error(
                                f"Error extracting with LLM for {safe_title}: {e}",
                                url=url,
                                log_file_name=log_file_path
                            )

                # Log to tracking sheet only if this is the final depth
                if tracking_logger and current_depth == max_depth:
                    tracking_logger.log_status(
                        part_number=title,
                        url=url,
                        crawl_status=crawl_status,
                        crawl_log=crawl_log,
                        extraction_status=extract_status,
                        extraction_log=extract_log
                    )

                return {
                    "title": title,
                    "url": url,
                    "part_links": part_links,
                    "cleaned_html": cleaned_html,
                    "h1_text": h1_text,  # Return the H1 text used for directory creation
                    "saved_json": saved_json,
                    "saved_html": saved_html,
                    "page_directory": page_directory
                }

        tasks = [process_with_semaphore(row) for row in rows]
        task_results = await asyncio.gather(*tasks, return_exceptions=True)

        for task_result in task_results:
            if isinstance(task_result, Exception):
                self.logger.log_error(
                    f"Error during concurrent processing: {task_result}",
                    log_file_name=log_file_path
                )
                results.append({
                    "title": "unknown",
                    "url": "unknown",
                    "part_links": [],
                    "cleaned_html": "",
                    "h1_text": "unknown",  # Indicate unknown H1 text in case of error
                    "saved_json": False,
                    "saved_html": False
                })
            else:
                results.append(task_result)

        # For Misumi: Call product_specification crawl for each subcategory folder
        if is_misumi and subcategory_folders_for_spec:
            for idx, subfolder in enumerate(subcategory_folders_for_spec):
                print(f"\n📄 Crawling product_specification for subcategory {idx+1}/{len(subcategory_folders_for_spec)}: {os.path.basename(subfolder)}")
                await self.crawl_product_specification_misumi(
                    crawler, rows[idx] if idx < len(rows) else rows[0], subfolder, log_file_path, wait_for_timeout_ms=50000
                )

        # RECURSIVE: If we're not at max depth, recurse for each result into its own directory
        if current_depth < max_depth:
            for result in results:
                if isinstance(result, dict) and result.get('part_links') and result.get('page_directory'):
                    next_level_rows = [
                        {"title": link.get("part_number_title", "unknown"), "url": link.get("part_number_url", "")}
                        for link in result['part_links']
                    ]
                    
                    if next_level_rows:
                        print(f"\n🔄 Recursing to depth {current_depth + 1} for {result['title']} into {result['page_directory']}...")
                        try:
                            # Reuse the same tracking_logger for all depths
                            # This ensures all tracking goes to the single root-level tracking file
                            subcategory_tracking_logger = tracking_logger
                            
                            # Process subfolders sequentially to avoid overwhelming the server
                            # Within each subfolder, max_concurrent requests will be used
                            await self.process_multiple_urls_concurrent(
                                crawler=crawler,
                                rows=next_level_rows,
                                max_concurrent=max_concurrent,
                                output_folder=result['page_directory'], # Use specific folder
                                log_file_name=log_file_name,
                                current_depth=current_depth + 1,
                                max_depth=max_depth,
                                extract_with_llm=extract_with_llm,
                                excel_output_dir=excel_output_dir,
                                website_id=website_id,
                                tracking_logger=subcategory_tracking_logger,
                                root_category_name=root_category_name
                            )
                        except Exception as e:
                            self.logger.log_error(
                                f"Error in recursive processing at depth {current_depth + 1}: {e}",
                                log_file_name=log_file_path
                            )
        return results

    async def crawl_product_specification_misumi(
        self,
        crawler: AsyncWebCrawler,
        first_row: dict,
        output_folder: str,
        log_file_path: str,
        wait_for_timeout_ms: int = 50000
    ):
        """Test crawling the first URL without clicking #codeList (Misumi only).

        This method tests if the page content is accessible without the initial tab click.
        The result is saved as product_specification_{folder_name}.html for analysis.
        Additionally, extract images from pad_b15 class for Misumi USA and make them available for LLM processing.

        Args:
            crawler: The AsyncWebCrawler instance
            first_row: Dictionary containing 'title' and 'url' for the first URL
            output_folder: Directory where the test result will be saved
            log_file_path: Path to the log file
            wait_for_timeout_ms: Timeout for waiting for page load
        """
        url = first_row.get("url", "")
        title = first_row.get("title", "unknown")

        if not url:
            return

        print(f"\n🧪 Testing 'no-click' crawl for first URL: {url}")

        try:
            from crawl4ai.async_configs import CrawlerRunConfig, CacheMode
            from bs4 import BeautifulSoup
            run_cfg = CrawlerRunConfig(
                url=url,
                cache_mode=CacheMode.BYPASS,
                page_timeout=50000,
                wait_for_timeout=wait_for_timeout_ms,
                scan_full_page=True,
                scroll_delay=0.3,
                simulate_user=True,
                verbose=False,
            )
            crawler.crawler_strategy.set_hook("before_retrieve_html", Crawl4AIHooks.before_retrieve_html)
            result = await asyncio.wait_for(
                crawler.arun(url=url, config=run_cfg),
                timeout=120  # 2 minute timeout
            )

            if result.success and result.html:
                # Get folder name from output_folder (e.g., "Clean__Pack_Brackets_for_Cam_Followers_-_L-Shaped")
                folder_name = os.path.basename(output_folder)

                # Extract images from pad_b15 class
                soup = BeautifulSoup(result.html, "html.parser")
                pad_b15_elements = soup.find_all(class_="pad_b15")

                image_alt_list = []
                image_pass_list = []
                seen_images = set()  # Track unique images by src to avoid duplicates

                for element in pad_b15_elements:
                    # Find all img tags within this pad_b15 element
                    img_tags = element.find_all("img")
                    for img in img_tags:
                        # Extract src attribute (image path)
                        src = img.get("src", "")
                        
                        # Skip if no src or already seen (deduplicate)
                        if not src or src in seen_images:
                            continue
                        
                        seen_images.add(src)
                        
                        # Extract alt attribute (use src filename as fallback if alt is empty)
                        alt_text = img.get("alt", "")
                        if not alt_text:
                            # Use filename from src as fallback alt text
                            alt_text = src.split('/')[-1].split('.')[0] if '/' in src else src
                        
                        image_alt_list.append(alt_text)
                        image_pass_list.append(src)

                # Store image data as instance variable to be accessible by other methods
                # This allows the LLM extraction process to access the image data directly
                print(f"   🔍 DEBUG: Storing images with key: '{folder_name}'")
                print(f"   🔍 DEBUG: Image counts - alt: {len(image_alt_list)}, pass: {len(image_pass_list)}")
                if hasattr(self, '_image_data_storage'):
                    self._image_data_storage[folder_name] = {
                        'image_alt': image_alt_list,
                        'image_pass': image_pass_list
                    }
                else:
                    self._image_data_storage = {
                        folder_name: {
                            'image_alt': image_alt_list,
                            'image_pass': image_pass_list
                        }
                    }

                print(f"   ✅ Extracted {len(image_alt_list)} image pairs (src + alt) from pad_b15 class")
                print(f"   ✅ Stored in _image_data_storage under key: '{folder_name}'")

                # Save to product_specification_{folder_name}.html
                spec_filename = f"product_specification_{folder_name}.html"
                spec_filepath = os.path.join(output_folder, spec_filename)

                # Ensure output folder exists
                os.makedirs(output_folder, exist_ok=True)

                # Save the raw HTML (not cleaned)
                FileHandler.save_html(result.html, spec_filepath, extract_main=False)

                print(f"   ✅ No-click test SUCCESS → Saved to {spec_filename}")
            else:
                error_msg = result.error_message if hasattr(result, 'error_message') else "Unknown error"
                print(f"   ❌ No-click test FAILED: {error_msg}")

        except asyncio.TimeoutError:
            print(f"   ⏱️  No-click test TIMEOUT (exceeded 120s)")
        except Exception as e:
            print(f"   ❌ No-click test ERROR: {str(e)}")
            self.logger.log_error(
                f"Error during no-click test for {url}: {e}",
                url=url,
                log_file_name=log_file_path
            )

