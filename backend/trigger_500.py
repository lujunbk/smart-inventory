from fastapi.testclient import TestClient
from main import app
import json
from services.auth import AuthService
from models.user import User

client = TestClient(app)

# Create a mock token for admin
token = AuthService.create_access_token(data={"sub": "admin", "user_id": 2})

def test_products():
    print("Verifying /api/products by store...")
    for sid in [1, 2]:
        print(f"Testing store_id={sid}...", end=" ", flush=True)
        res = client.get(
            f"/api/products?page=1&page_size=20&store_id={sid}",
            headers={"Authorization": f"Bearer {token}"}
        )
        if res.status_code == 200:
            data = res.json()
            print(f"OK (Total: {data['total']}, Items in list: {len(data['items'])})")
            if data['items']:
                print(f"  Latest item: ID {data['items'][0]['id']}, Name '{data['items'][0]['name']}'")
        else:
            print(f"FAILED: {res.status_code}")
            break

if __name__ == "__main__":
    try:
        test_products()
    except Exception as e:
        import traceback
        print(f"Test script failed with: {e}")
        traceback.print_exc()
