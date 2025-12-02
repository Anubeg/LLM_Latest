"""
Resource Calculator - Calculates maximum parallel workers based on system resources.

This module provides utilities to determine the optimal number of parallel crawl jobs
based on available CPU and memory resources, preventing system overload.
"""
import os
import psutil


class ResourceCalculator:
    """Calculates optimal worker count based on available system resources."""
    
    # Constants for resource requirements per worker
    MEMORY_PER_WORKER_GB = 1.0  # 1GB per worker (Playwright browser + Python process)
    CPU_CORES_PER_WORKER = 2    # 2 CPU cores per worker for optimal performance
    MIN_MEMORY_RESERVE_GB = 2.0 # Reserve 2GB for system and other processes (for max calculation)
    RECOMMENDED_MEMORY_RESERVE_GB = 4.0  # Reserve 4GB for recommended calculation (more conservative)
    MAX_WORKERS_CAP = 6         # Maximum workers allowed (safety cap)
    RECOMMENDED_CPU_UTILIZATION = 0.7  # Use only 70% of CPU cores for recommended value
    
    @staticmethod
    def get_max_parallel_workers():
        """Calculate both recommended and maximum parallel workers based on system resources.
        
        This method dynamically detects CPU cores and available memory, then calculates:
        - Recommended workers: Safe number that leaves ample system resources
        - Maximum workers: Absolute maximum before system overload
        
        Returns:
            dict: Dictionary containing:
                - recommended_workers (int): Safe number to prevent system overload
                - max_workers (int): Absolute maximum parallel workers
                - cpu_count (int): Total CPU cores detected
                - total_memory_gb (float): Total system memory in GB
                - available_memory_gb (float): Available memory in GB
                - recommended_limit_factor (str): Bottleneck for recommended ('memory', 'cpu', or 'safety_cap')
                - max_limit_factor (str): Bottleneck for maximum ('memory', 'cpu', or 'safety_cap')
                - reasoning (str): Explanation of the calculation
        
        Example:
            >>> info = ResourceCalculator.get_max_parallel_workers()
            >>> print(f"Recommended: {info['recommended_workers']}, Max: {info['max_workers']}")
            Recommended: 2, Max: 4
        """
        # Get system resources
        cpu_count = os.cpu_count() or 4  # Fallback to 4 if detection fails
        memory = psutil.virtual_memory()
        total_memory_gb = memory.total / (1024 ** 3)
        available_memory_gb = memory.available / (1024 ** 3)
        
        # ===== CALCULATE RECOMMENDED (SAFE) VALUES =====
        # Use conservative memory reserve
        usable_memory_recommended = max(0, available_memory_gb - ResourceCalculator.RECOMMENDED_MEMORY_RESERVE_GB)
        recommended_workers_by_memory = max(1, int(usable_memory_recommended / ResourceCalculator.MEMORY_PER_WORKER_GB))
        
        # Use only 70% of CPU cores for recommended
        recommended_workers_by_cpu = max(1, int((cpu_count * ResourceCalculator.RECOMMENDED_CPU_UTILIZATION) / ResourceCalculator.CPU_CORES_PER_WORKER))
        
        # Take minimum (bottleneck determines capacity)
        recommended_workers = min(
            recommended_workers_by_memory,
            recommended_workers_by_cpu,
            ResourceCalculator.MAX_WORKERS_CAP
        )
        
        # Determine recommended limit factor
        if recommended_workers == recommended_workers_by_memory:
            recommended_limit_factor = "memory"
        elif recommended_workers == recommended_workers_by_cpu:
            recommended_limit_factor = "cpu"
        else:
            recommended_limit_factor = "safety_cap"
        
        # ===== CALCULATE MAXIMUM (ABSOLUTE) VALUES =====
        # Use minimal memory reserve
        usable_memory_max = max(0, available_memory_gb - ResourceCalculator.MIN_MEMORY_RESERVE_GB)
        max_workers_by_memory = max(1, int(usable_memory_max / ResourceCalculator.MEMORY_PER_WORKER_GB))
        
        # Use all CPU cores for maximum
        max_workers_by_cpu = max(1, cpu_count // ResourceCalculator.CPU_CORES_PER_WORKER)
        
        # Take minimum (bottleneck determines capacity)
        max_workers = min(
            max_workers_by_memory,
            max_workers_by_cpu,
            ResourceCalculator.MAX_WORKERS_CAP
        )
        
        # Determine max limit factor
        if max_workers == max_workers_by_memory:
            max_limit_factor = "memory"
        elif max_workers == max_workers_by_cpu:
            max_limit_factor = "cpu"
        else:
            max_limit_factor = "safety_cap"
        
        # Build reasoning text
        reasoning = f"""
Recommended: Memory allows {recommended_workers_by_memory}, CPU allows {recommended_workers_by_cpu} → {recommended_workers} workers (safe)
Maximum: Memory allows {max_workers_by_memory}, CPU allows {max_workers_by_cpu} → {max_workers} workers (absolute max)
        """.strip()
        
        return {
            "recommended_workers": recommended_workers,
            "max_workers": max_workers,
            "cpu_count": cpu_count,
            "total_memory_gb": round(total_memory_gb, 1),
            "available_memory_gb": round(available_memory_gb, 1),
            "recommended_limit_factor": recommended_limit_factor,
            "max_limit_factor": max_limit_factor,
            "reasoning": reasoning
        }
    
    @staticmethod
    def get_resource_info_text():
        """Get formatted resource information as human-readable text.
        
        Returns:
            str: Formatted resource information string
        """
        info = ResourceCalculator.get_max_parallel_workers()
        return f"""
**System Resources:**
- CPU Cores: {info['cpu_count']}
- Total Memory: {info['total_memory_gb']} GB
- Available Memory: {info['available_memory_gb']} GB
- **Recommended Parallel Crawls:** {info['recommended_workers']} (safe)
- **Maximum Parallel Crawls:** {info['max_workers']} (risky)

{info['reasoning']}
        """.strip()
