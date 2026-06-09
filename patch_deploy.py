import paramiko
import os
import zipfile

# 服务器配置
HOST = "38.76.202.50"
USERNAME = "root"
PASSWORD = "wqCmLQKoVr70"
REMOTE_DIR = "/root/yc_project"

def quick_patch():
    files = [
        ("backend/api/purchases.py", "backend/api/purchases.py"),
        ("backend/services/inventory.py", "backend/services/inventory.py"),
        ("backend/services/product.py", "backend/services/product.py"),
        ("backend/api/products.py", "backend/api/products.py"),
    ]
    
    try:
        print(f"Connecting to {HOST}...")
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(HOST, username=USERNAME, password=PASSWORD, timeout=30, banner_timeout=60)
        
        sftp = ssh.open_sftp()
        for local, remote_rel in files:
            local_path = os.path.join(os.getcwd(), local)
            remote_path = f"{REMOTE_DIR}/{remote_rel}"
            print(f"Patching {remote_path}...")
            sftp.put(local_path, remote_path)
            
        print("Restarting service...")
        ssh.exec_command("systemctl restart yc-backend")
        ssh.close()
        print("Success!")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    quick_patch()
