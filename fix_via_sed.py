import subprocess
import os

def fix_with_sed():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    # The problematic line in api/purchases.py
    # From: predicted_price = prediction.get("predicted_price")
    # To: predicted_price = prediction.get("predicted_price") or buy_p
    
    # We'll use a very simple and robust replacement
    cmd_sed = "sed -i 's/predicted_price = prediction.get(\"predicted_price\")/predicted_price = prediction.get(\"predicted_price\") or buy_p/g' /root/yc_project/backend/api/purchases.py"
    cmd_restart = "systemctl restart yc-backend"
    
    print(f"Executing sed on remote...")
    try:
        # Using plink with -pw is the only way since paramiko/scp failed
        res = subprocess.run(["plink", "-pw", pw, f"{user}@{host}", cmd_sed], capture_output=True, text=True, timeout=30)
        print(f"Sed Output: {res.stdout}")
        print(f"Sed Error: {res.stderr}")
        
        if res.returncode == 0:
            print("Successfully updated purchases.py! Restarting service...")
            subprocess.run(["plink", "-pw", pw, f"{user}@{host}", cmd_restart], capture_output=True, text=True, timeout=30)
            print("Restarted.")
        else:
            print("Sed failed.")
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    fix_with_sed()
