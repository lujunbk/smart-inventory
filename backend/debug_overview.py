
import requests
import traceback
import sys

def debug_overview():
    base_url = "http://127.0.0.1:8000"
    try:
        login_resp = requests.post(f"{base_url}/api/auth/login", json={"username": "testuser", "password": "password123"})
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        print("Testing overview for store_id=2...")
        resp = requests.get(f"{base_url}/api/inventory/overview?store_id=2", headers=headers)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 500:
            print(f"Error: {resp.json()}")
        else:
            print(f"Success: {resp.text[:200]}")
    except Exception as e:
        print(f"Exception: {str(e)}")
        # If possible, check the last_error.txt if I re-enable it
        
if __name__ == "__main__":
    debug_overview()
