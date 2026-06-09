import requests
import json

def debug_api():
    url = "http://38.76.202.50/api"
    login_data = {"username": "admin", "password": "admin123"}
    
    r = requests.post(f"{url}/auth/login", json=login_data)
    token = r.json().get("access_token")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Check List
    r_list = requests.get(f"{url}/purchases/orders?page=1&page_size=5&store_id=1", headers=headers)
    print("LIST ITEM 0:")
    print(json.dumps(r_list.json()["items"][0], indent=2, ensure_ascii=False))
    
    # Check Detail
    order_id = "PO-20260227155102-0A5C3C"
    r_detail = requests.get(f"{url}/purchases/orders/{order_id}", headers=headers)
    data = r_detail.json()
    print(f"\nDETAIL ORDER: {order_id}")
    for item in data["items"]:
        print(f"Product: {item.get('product_name')}")
        print(f"  purchase_price: {item.get('purchase_price')} ({type(item.get('purchase_price'))})")
        print(f"  current_price: {item.get('current_price')} ({type(item.get('current_price'))})")
        print(f"  predicted_price: {item.get('predicted_price')} ({type(item.get('predicted_price'))})")
        print(f"  predicted_profit: {item.get('predicted_profit')} ({type(item.get('predicted_profit'))})")

if __name__ == "__main__":
    debug_api()
