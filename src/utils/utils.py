"""
Crawler Utilities Module
Contains helper classes for logging, URL processing, file I/O, and configuration.
"""
import json
import yaml
import os
import traceback
from datetime import datetime
from typing import Dict, Any


class CrawlerLogger:
    """Handles logging during crawling operations."""
    
    @staticmethod
    def log_error(error_message: str, url: str = "N/A", log_file_name: str = "error_logs.txt"):
        """Logs an error message to the console and a file.

        Args:
            error_message: The error message to log.
            url: The URL associated with the error. Defaults to "N/A".
            log_file_name: The file to write the log to. Defaults to "error_logs.txt".
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        prefix = "ERROR" if "Error" in error_message or "Critical" in error_message else "WARNING"
        log_entry = f"[{timestamp}] {prefix} ({url}): {error_message.splitlines()[0]}\n"
        print(f"\n🚨 {prefix}: {error_message.splitlines()[0]} (URL: {url})")
        
        try:
            with open(log_file_name, "a", encoding="utf-8") as f:
                f.write(log_entry)
                full_trace = traceback.format_exc()
                if full_trace and full_trace.strip() and "NoneType: None" not in full_trace:
                    f.write(full_trace)
                f.write("-" * 50 + "\n")
        except Exception as e:
            print(f"FATAL: Could not write to {log_file_name}: {e}")
    
    @staticmethod
    def log_info(message: str):
        """Logs an informational message to the console.

        Args:
            message: The message to log.
        """
        print(f"ℹ️  {message}")
    
    @staticmethod
    def log_success(message: str):
        """Logs a success message to the console.

        Args:
            message: The message to log.
        """
        print(f"✅ {message}")


class URLUtils:
    """URL processing utilities."""
    
    @staticmethod
    def convert_to_absolute_url(url: str, base_url: str = "") -> str:
        """Converts a relative URL to an absolute URL.

        Args:
            url: The URL to convert.
            base_url: The base URL to use if the URL is relative.

        Returns:
            The absolute URL.
        """
        if url.startswith(('http://', 'https://')):
            return url
        elif url.startswith('/'):
            return base_url + url
        else:
            return base_url + "/" + url
    
    @staticmethod
    def sanitize_filename(title: str) -> str:
        """Sanitizes a string to be used as a valid filename.

        This function takes a string and performs the following operations:
        1. Strips leading and trailing whitespace first.
        2. Replaces forward slashes ('/') with dashes ('-').
        3. Removes any characters that are not alphanumeric, spaces, underscores, or dashes.
        4. Replaces spaces with underscores.

        Args:
            title: The string to sanitize.

        Returns:
            The sanitized string, safe to use as a filename.
        """
        # Strip leading and trailing whitespace first
        title = title.strip()
        # Replace forward slashes with dashes first
        title = title.replace("/", "-")
        # Keep alphanumeric, spaces, underscores, and dashes
        safe = "".join(c for c in title if c.isalnum() or c in (" ", "_", "-"))
        return safe.replace(" ", "_")


class FileHandler:
    """File I/O operations."""
    
    @staticmethod
    def save_json(data: Any, output_path: str):
        """Saves a Python object to a JSON file.

        This function will create the directory if it does not exist.

        Args:
            data: The Python object to save.
            output_path: The path to the output JSON file.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    def extract_main_content(html_content: str) -> str:
        """Extracts the <main> tag content from an HTML string.

        Args:
            html_content: The HTML content.

        Returns:
            The content of the <main> tag, or the original HTML if no <main> tag is found.
        """
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html_content, 'html.parser')
        main_content = soup.find('main')
        
        if main_content:
            return main_content.prettify()
        return html_content  # Return original if no <main> tag found
    
    @staticmethod
    def save_html(content: str, output_path: str, extract_main: bool = False):
        """Saves HTML content to a file.

        This function will create the directory if it does not exist.

        Args:
            content: The HTML content to save.
            output_path: The path to the output HTML file.
            extract_main: If True, only the content of the <main> tag will be saved.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Extract main content if requested
        if extract_main:
            content = FileHandler.extract_main_content(content)
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
    
    @staticmethod
    def read_json(file_path: str) -> Any:
        """Reads a JSON file and returns its content as a Python object.

        Args:
            file_path: The path to the JSON file.

        Returns:
            The content of the JSON file.
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    @staticmethod
    def read_html(file_path: str) -> str:
        """Reads an HTML file and returns its content as a string.

        Args:
            file_path: The path to the HTML file.

        Returns:
            The content of the HTML file.
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()


class ConfigHandler:
    """Configuration management."""
    
    def __init__(self):
        """Initializes the ConfigHandler."""
        self.config: Dict[str, Any] = {}
    
    def load_config(self, config_path: str):
        """Loads a JSON configuration file.

        Args:
            config_path: The path to the configuration file.

        Returns:
            The loaded configuration.
        """
        with open(config_path, 'r', encoding='utf-8') as f:
            if config_path.endswith(('.yaml', '.yml')):
                self.config = yaml.safe_load(f)
            else:
                self.config = json.load(f)
        return self.config
    
    def get_website_config(self) -> Dict[str, Any]:
        """Gets the website-specific configuration.

        Returns:
            The website configuration dictionary.
        """
        return self.config.get("website", {})
    
    def get_website_id(self) -> str:
        """Get website ID from config (e.g., 'nsk', 'misumi').

        Returns:
            The website ID string.
        """
        return self.config.get("website_id", "misumi")
    
    def get_browser_config(self) -> Dict[str, Any]:
        """Gets the browser configuration.

        Returns:
            The browser configuration dictionary.
        """
        return self.config.get("crawler", {}).get("browser", {})
