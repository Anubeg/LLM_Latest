#!/usr/bin/env python
"""Quick script to test what the API returns for job status."""
import requests
import sys

if len(sys.argv) < 2:
    print("Usage: python test_api_response.py <job_id>")
    print("Example: python test_api_response.py 12345678")
    sys.exit(1)

job_id = sys.argv[1]
api_url = "http://localhost:8000"

print(f"Testing API endpoint: {api_url}/jobs/status/{job_id}")
print("=" * 60)

try:
    response = requests.get(f"{api_url}/jobs/status/{job_id}", timeout=5)
    print(f"Status Code: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    print("\nResponse Body:")
    print(response.text)
    
    if response.status_code == 200:
        data = response.json()
        print("\nParsed JSON:")
        print(f"  job_id: {data.get('job_id')}")
        print(f"  status: {data.get('status')}")
        print(f"  logs: {data.get('logs', 'NOT PRESENT')}")
        print(f"  logs length: {len(data.get('logs', ''))}")
        print(f"  extracted_data: {len(data.get('extracted_data', []))} items")
        
        if data.get('logs'):
            print("\nFirst 200 chars of logs:")
            print(data.get('logs')[:200])
except Exception as e:
    print(f"Error: {e}")
