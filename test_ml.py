import urllib.request
import json
import time

API_URL = "http://localhost:8014"

# 1. Wait for backend to be ready
print("Waiting for backend to wake up...")
for i in range(20):
    try:
        urllib.request.urlopen(f"{API_URL}/health", timeout=2)
        break
    except Exception:
        time.sleep(2)
else:
    print("❌ Backend did not start.")
    exit(1)

print("✅ Backend is UP!\n")

# 2. Upload Dataset
print("--- Uploading Dataset ---")
with open("test_data.csv", "rb") as f:
    boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="test_data.csv"\r\n'
        f"Content-Type: text/csv\r\n\r\n"
    ).encode('utf-8') + f.read() + f"\r\n--{boundary}--\r\n".encode('utf-8')

    req = urllib.request.Request(
        f"{API_URL}/api/datasets/upload",
        data=body,
        headers={'Content-Type': f'multipart/form-data; boundary={boundary}'},
        method='POST'
    )
    with urllib.request.urlopen(req) as res:
        print(res.read().decode())

# 3. Start Training
print("\n--- Starting Training ---")
req2 = urllib.request.Request(
    f"{API_URL}/api/train",
    data=json.dumps({"model_name": "Terminal Classifier", "dataset_id": 1}).encode('utf-8'),
    headers={'Content-Type': 'application/json'},
    method='POST'
)
with urllib.request.urlopen(req2) as res2:
    job_data = json.loads(res2.read().decode())
    job_id = job_data["job_id"]
    print(f"Started Job ID: {job_id}")

# 4. Poll Job Status
print("\n--- Polling Training Status ---")
while True:
    req3 = urllib.request.Request(f"{API_URL}/api/jobs/{job_id}")
    with urllib.request.urlopen(req3) as res3:
        status_data = json.loads(res3.read().decode())
        print(f"Status: {status_data['status']} | Logs: {status_data['logs']}")
        if status_data['status'] in ('COMPLETED', 'FAILED'):
            break
    time.sleep(2)

# 5. Get Models
print("\n--- Fetching Model Registry ---")
req4 = urllib.request.Request(f"{API_URL}/api/models")
with urllib.request.urlopen(req4) as res4:
    print(json.dumps(json.loads(res4.read().decode()), indent=2))
