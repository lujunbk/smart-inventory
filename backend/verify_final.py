
import requests

def verify_final():
    base_url = "http://127.0.0.1:8000"
    login = requests.post(f"{base_url}/api/auth/login", json={"username": "testuser", "password": "password123"}).json()
    token = login["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # 1. Check Stores
    stores = requests.get(f"{base_url}/api/stores", headers=headers).json()
    print(f"Stores available: {[s['name'] for s in stores]}")
    
    # 2. Check Predictions (without store_id, should default or get all)
    res = requests.get(f"{base_url}/api/prices/predict-all", headers=headers).json()
    items = res.get("items", [])
    has_pred = [i for i in items if i.get("predicted_price")]
    print(f"Predictions: Total Items={res.get('total')}, With Predictions={len(has_pred)}")
    
    # 3. Check Overview
    overview = requests.get(f"{base_url}/api/inventory/overview", headers=headers).json()
    print(f"Overview: SKU Count={overview.get('sku_count')}, Market Value={overview.get('total_market_value')}")

if __name__ == "__main__":
    verify_final()
