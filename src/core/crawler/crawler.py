"""
Web Crawler CLI
Simplified entry point for multi-level web crawling with LLM extraction.
"""

import asyncio
import os
import sys

from src.core.core import MultiLevelCrawler
from src.utils.utils import ConfigHandler, CrawlerLogger


def main():
    """Main entry point for the web crawler CLI.

    This function parses command-line arguments, loads the configuration,
    and starts the multi-level crawling process.
    """
    if len(sys.argv) < 5:
        print(
            "Usage: python -m crawler.crawler <url> <output_folder> <max_depth> <config_file> [--llm] [--excel]"
        )
        print("   url: Direct URL to start crawling")
        print("   output_folder: Directory where results will be saved")
        print("   max_depth: Crawling depth (e.g., 1, 2, 3)")
        print("   config_file: Config file path (e.g., configs/nsk_config.yaml)")
        print("   --llm: Extract data with LLM after crawling")
        print("   --excel: Save extracted data to Excel")
        print()
        print("Example:")
        print( '  python -m crawler.crawler "https://www.oss.nsk.com/products/bearing-accessories/nut.html" output_results_nsk_nut 3 configs/nsk_config.yaml')
        sys.exit(1)

    url = sys.argv[1]
    output_dir = sys.argv[2]
    max_depth = int(sys.argv[3])
    config_file = (
        sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else None
    )

    extract_llm = "--llm" in sys.argv
    save_excel = "--excel" in sys.argv

    # If no config file provided, try to find one
    if not config_file:
        config_files = (
            [f for f in os.listdir("config/crawler") if f.endswith(".yaml")]
            if os.path.exists("config/crawler")
            else []
        )
        if config_files:
            config_file = os.path.join("config/crawler", config_files[0])
            print(f"⚠️  No config specified, using: {config_file}")
        else:
            print("❌ Error: No config file found in config/crawler/ directory")
            sys.exit(1)

    logger = CrawlerLogger()

    try:
        config_handler = ConfigHandler()
        config_handler.load_config(config_file)

        print(f"✅ Loaded configuration from: {config_file}")
        print(f"🔗 URL: {url}")
        print(f"📂 Output directory: {output_dir}")
        print(f"📊 Max crawling depth: {max_depth}")
        if extract_llm:
            print("🤖 LLM extraction: ENABLED")
        if save_excel:
            print("📊 Excel export: ENABLED")

        crawler = MultiLevelCrawler(config_handler, logger)
        asyncio.run(
            crawler.multi_level_crawl(
                url,
                output_dir,
                max_depth,
                extract_with_llm=extract_llm,
                save_to_excel=save_excel,
            )
        )

        print("\n✅ Crawling completed successfully!")

    except Exception as e:
        import traceback

        logger.log_error(
            f"Critical error: {e}\n{traceback.format_exc()}",
            log_file_name="error_logs_critical.txt",
        )
        print(f"❌ Error: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
