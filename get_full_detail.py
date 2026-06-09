import requests
import json

def get_detail():
    url = "http://38.76.202.50/api"
    login_data = {"username": "admin", "password": "admin123"}
    r = requests.post(f"{url}/auth/login", json=login_data)
    token = r.json().get("access_token")
    headers = {"Authorization": f"Bearer {token}"}
    
    order_id = "PO-20260227155102-0A5C3C"
    r_detail = requests.get(f"{url}/purchases/orders/{order_id}", headers=headers)
    with open("full_detail.json", "w", encoding="utf-8") as f:
        json.dump(r_detail.json(), f, indent=2, ensure_ascii=False)
    print("Done")

if __name__ == "__main__":
    get_detail()
