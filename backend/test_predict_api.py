
import requests
import json

def test_api():
    base_url = "http://127.0.0.1:8000"
    login_resp = requests.post(f"{base_url}/api/auth/login", json={"username": "testuser", "password": "password123"})
    if login_resp.status_code != 200:
        print(f"Login failed: {login_resp.text}")
        return
    
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Test Store 1 (Where we migrated data)
    print("--- Testing predict-all for Store 1 ---")
    resp = requests.get(f"{base_url}/api/prices/predict-all?store_id=1", headers=headers)
    if resp.status_code == 200:
        data = resp.json()
        print(f"Total items: {data.get('total')}")
        items = data.get('items', [])
        has_pred = [i for i in items if i.get('predicted_price')]
        if has_pred:
            print(f"First item with prediction: {has_pred[0]}")
        elif items:
            print(f"First item (no prediction): {items[0]}")
    else:
        print(f"Failed Store 1: {resp.status_code} - {resp.text}")

    # Test Store 2 (Default store)
    print("\n--- Testing predict-all for Store 2 ---")
    resp = requests.get(f"{base_url}/api/prices/predict-all?store_id=2", headers=headers)
    if resp.status_code == 200:
        data = resp.json()
        print(f"Total items: {data.get('total')}")
    else:
        print(f"Failed Store 2: {resp.status_code} - {resp.text}")

if __name__ == "__main__":
    test_api()
