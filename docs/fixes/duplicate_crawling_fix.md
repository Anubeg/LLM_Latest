# Duplicate Crawling Issue - Fixed

## Problem Summary
The crawler was processing each URL **twice**, causing duplicate entries in the Excel output files:
- **Expected:** 19 unique part numbers
- **Actual:** 27 rows (with 8 duplicates and growing)

## Root Cause
In `src/core/core.py`, there were **TWO identical code blocks** that processed the same `part_links`:

### Duplicate Block 1 (Lines 127-152)
```python
if current_depth < max_depth and result.get("part_links"):
    # For each link, recursively crawl to go deeper in the hierarchy
    for link in result["part_links"]:
        await self.crawl_recursive(...)  # Recursive crawl - one by one
```

### Duplicate Block 2 (Lines 170-216) - **REMOVED**
```python
if current_depth < max_depth and result.get("part_links"):
    # Collect all links into a batch for concurrent processing
    link_batch = []
    for link in result["part_links"]:
        link_batch.append(...)
    
    # Process all links concurrently instead of one-by-one
    await self.concurrent_processor.process_multiple_urls_concurrent(...)
```

## Why This Caused Duplicates
1. Both blocks checked the **same condition**: `if current_depth < max_depth and result.get("part_links")`
2. Both blocks processed the **same `result["part_links"]` array**
3. Each URL was crawled **twice**:
   - First time: Via recursive `crawl_recursive()` call
   - Second time: Via concurrent batch `process_multiple_urls_concurrent()` call
4. Each successful crawl **appends to Excel** (`flatten_extracted_data_to_excel()`)
5. Result: **Double entries** for the same part numbers

## Fix Applied
**Removed the second duplicate block (lines 165-216)** from `src/core/core.py`

### Why Remove the Second Block?
- The **first block** is inside the main `try/except`, providing better error handling
- **Recursive crawling** is the intended design pattern for tree-like traversal
- The second block was likely added as an optimization attempt but created a race condition

### What Was Removed:
- Lines 165-168: Cancellation check before batch processing
- Lines 169-216: Complete duplicate batch processing logic

## Files Modified
- `src/core/core.py` - Removed duplicate link processing logic (52 lines)

## Testing Recommendations
1. **Stop the current running job** (it will continue producing duplicates with old code)
2. **Delete the current Excel file** with duplicates
3. **Restart the services** to load the new code:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.override.yml restart worker
   ```
4. **Start a fresh crawl job** and verify:
   - No duplicate URLs are being crawled
   - Excel file contains only unique entries (19 rows expected)
   - Check logs for the message "Processing batch of X links..." - should NOT appear

## Expected Behavior After Fix
- Each URL should be crawled **only once**
- Excel file should contain **exactly 19 rows** (one per unique series)
- No duplicate part numbers in the output

## Additional Notes
- The frontend UI status issue was **separately fixed** in `status_helpers.py`
- Both fixes are **independent** and address different issues:
  - **This fix**: Prevents duplicate crawling
  - **Frontend fix**: Ensures UI updates correctly when jobs complete
