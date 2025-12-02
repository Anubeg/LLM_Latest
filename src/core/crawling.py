"""
Core crawling module - Bridge between old main.py and new consolidated crawler.
Provides backward compatibility while using the new consolidated crawler.core module.
"""

from typing import AsyncGenerator, Dict, Any
from src.utils.utils import ConfigHandler, CrawlerLogger
from src.core.core import MultiLevelCrawler


async def run_crawl(
    developer_config: Dict[str, Any],
    start_url: str,
    output_folder: str,
    max_depth: int = 3,
    extract_llm: bool = True,
    save_excel: bool = True,
    cancellation_check_func=None,
    progress_callback=None
) -> AsyncGenerator[dict, None]:
    """Runs the crawler with the specified configuration, yielding status updates.

    This function acts as a bridge between the old `main.py` expectations and the
    new consolidated crawler, providing backward compatibility.

    Args:
        developer_config: The developer configuration dictionary.
        start_url: The URL to start crawling from.
        output_folder: The directory where crawled results will be saved.
        max_depth: The maximum depth to crawl. Defaults to 3.
        extract_llm: Whether to extract data with an LLM after crawling. Defaults to True.
        save_excel: Whether to save extracted data to Excel. Defaults to True.
        cancellation_check_func: Optional async function that returns True if crawl should be cancelled.
        progress_callback: Optional async function to report progress.

    Yields:
        A dictionary containing status updates with keys like 'status', 'message',
        'discovered_count', etc.
    """
    try:
        # Configuration is now passed directly as a dictionary
        config_data = developer_config
        
        # Configuration loaded - initialize logger
        logger = CrawlerLogger()
        
        yield {"status": "started", "message": "Configuration loaded successfully"}
        yield {"status": "started", "message": f"Start URL: {start_url}"}
        yield {"status": "started", "message": f"Results directory: {output_folder}"}
        
        # Direct URL crawling
        yield {"status": "started", "message": "Starting crawl..."}
        
        # Create ConfigHandler and set config
        config_handler = ConfigHandler()
        config_handler.config = config_data  # Set the loaded config directly
        
        # Create crawler instance with ConfigHandler
        crawler = MultiLevelCrawler(config_handler, logger)
        
        # Run the multi-level crawl
        await crawler.multi_level_crawl(
            start_url,
            output_folder,
            max_depth=max_depth,
            extract_with_llm=extract_llm,
            cancellation_check_func=cancellation_check_func,
            progress_callback=progress_callback
        )
        
        yield {
            "status": "completed",
            "processed_urls": 1,
            "total_urls": 1,
            "crawled_parts": 1,
            "total_parts": 1,
            "failed_urls": 0,
            "failed_parts": 0
        }
            
    except Exception as e:
        import traceback
        yield {
            "status": "error",
            "message": f"Crawl failed: {str(e)}\n{traceback.format_exc()}"
        }

