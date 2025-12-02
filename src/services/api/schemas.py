from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class JobConfig(BaseModel):
    category_name: str
    start_url: str
    target_url_pattern: Optional[str] = None
    prompt: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    max_rows_per_file: Optional[int] = None # New field for Excel splitting

class JobStatus(BaseModel):
    job_id: str
    status: str
    results_paths: Optional[List[str]] = None
    s3_keys: Optional[List[str]] = None # New field # Changed to a list
    logs: Optional[str] = ""  # Live logs from the crawler
    extracted_data: Optional[List[Dict[str, Any]]] = []  # Extracted product data
    duration_seconds: Optional[int] = None  # Job duration in seconds
    cpu_usage_percent: Optional[float] = None  # System CPU usage at completion
    memory_used_gb: Optional[float] = None  # System memory used in GB
    memory_percent: Optional[float] = None  # System memory usage percentage

class StartJobPayload(BaseModel):
    developer_config: Dict[str, Any]
    prompt: str
    brand_name: str
    category_name: str
    start_url: str
    depth: int
    extract_with_llm: bool = True
    export_excel: bool = True