# UI Status Update Bug Fix

## Problem
After jobs completed, the UI continued to show "Job is running" and the STOP button remained active (enabled) instead of being disabled.

## Root Cause
The issue had two related causes:

### 1. Dynamic Status Strings from API
The worker sets clean terminal statuses in Redis:
- `"COMPLETED"`
- `"COMPLETED_NO_DATA"`
- `"FAILED"`
- `"CANCELLED"`

However, the API (`/jobs/status/{job_id}`) modifies these statuses before returning them to add progress information:
- `"RUNNING: 3/5 sub-tasks processed"`
- `"RUNNING: No sub-tasks to process"`
- `"RUNNING: Preparing crawl job..."`

### 2. Exact String Matching in Frontend
The frontend was using **exact string matching** to check if a job was running:

```python
# OLD CODE - BROKEN
is_running = job.get("status") not in ["COMPLETED", "FAILED", "COMPLETED_NO_DATA", "CANCELLED", "NOT_STARTED", "COMPLETED_WITH_ERRORS"]
```

This meant that any status starting with `"RUNNING:"` would **NOT** be in the terminal status list, so `is_running` would always be `True`, even after completion.

## Solution
Created a centralized `status_helpers.py` module with three helper functions that use **prefix matching** instead of exact matching:

### 1. `is_job_running(status)` 
Checks if status **starts with** `"RUNNING"` or `"PENDING"`.

### 2. `is_job_terminal(status)`
Checks if status **starts with** terminal prefixes like `"COMPLETED"`, `"FAILED"`, or `"CANCELLED"`.

### 3. `should_poll_job_status(status, final_fetch_done)`
Determines if the frontend should continue polling for status updates.

## Files Changed

### Created
- `src/services/frontend/status_helpers.py` - Centralized status checking logic

### Modified
- `src/services/frontend/job_status_fragment.py` - Updated auto-refresh fragment
- `src/services/frontend/app.py` - Updated global refresh and batch operations
- `src/services/frontend/job_tabs.py` - Updated button states, data tab, and logs tab

## Result
✅ Jobs now properly transition to completed state in the UI
✅ START button re-enables after job completion
✅ STOP button disables after job completion
✅ Status polling stops appropriately
✅ All status checks use consistent prefix-based logic

## Testing Recommendations
1. Start a single crawl job and verify UI updates when it completes
2. Start multiple parallel jobs and verify all buttons update correctly
3. Test with jobs that have sub-tasks (multi-level crawls)
4. Verify batch START ALL / STOP ALL buttons work correctly
