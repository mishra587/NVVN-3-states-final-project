import urllib.request
import urllib.error
import json

url = "http://localhost:8000/api/auth/login"
data = {
    "user_id": "NVVN1234",
    "password": "NVVN@Admin2024"
}
payload = json.dumps(data).encode("utf-8")
req = urllib.request.Request(
    url, 
    data=payload, 
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urllib.request.urlopen(req) as response:
        status_code = response.getcode()
        body = response.read().decode("utf-8")
        print(f"STATUS CODE: {status_code}")
        print("RESPONSE BODY:")
        print(json.dumps(json.loads(body), indent=2))
except urllib.error.HTTPError as e:
    print(f"HTTP ERROR: {e.code}")
    print(e.read().decode("utf-8"))
except Exception as e:
    print(f"ERROR: {str(e)}")
