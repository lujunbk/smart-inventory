
import requests
import json

def test_overview():
    base_url = "http://127.0.0.1:8000"
    login_resp = requests.post(f"{base_url}/api/auth/login", json={"username": "testuser", "password": "password123"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    resp = requests.get(f"{base_url}/api/inventory/overview?store_id=2", headers=headers)
    print(f"Overview S2: {resp.status_code}")
    if resp.status_code == 200:
        print(json.dumps(resp.json(), indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test_overview()
