
import requests

def test_store2_predictions():
    base_url = "http://127.0.0.1:8000"
    login_resp = requests.post(f"{base_url}/api/auth/login", json={"username": "testuser", "password": "password123"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    resp = requests.get(f"{base_url}/api/prices/predict-all?store_id=2", headers=headers)
    data = resp.json()
    items = data.get('items', [])
    has_pred = [i for i in items if i.get('predicted_price')]
    print(f"Store 2: Total Items: {len(items)}, Items with Predictions: {len(has_pred)}")
    if has_pred:
        print(f"Sample prediction: {has_pred[0]}")

if __name__ == "__main__":
    test_store2_predictions()
