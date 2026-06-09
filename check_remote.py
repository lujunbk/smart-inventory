import paramiko
import os

def check_remote_files():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        print(f"Connecting to {host}...")
        ssh.connect(host, username=user, password=password, banner_timeout=60, timeout=30)
        
        files = [
            ("/root/yc_project/backend/api/purchases.py", "predicted_price = prediction.get"),
            ("/root/yc_project/backend/services/inventory.py", "mp = float(market_price)"),
            ("/root/yc_project/backend/services/product.py", "pur_price_subq = db.query")
        ]
        
        for path, search in files:
            print(f"\n--- Checking {path} ---")
            stdin, stdout, stderr = ssh.exec_command(f"grep -C 2 '{search}' {path}")
            content = stdout.read().decode()
            if content:
                print(content)
            else:
                print("Pattern not found or file missing.")
                # Show file size just in case
                stdin, stdout, stderr = ssh.exec_command(f"ls -l {path}")
                print(stdout.read().decode())
                
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_remote_files()
