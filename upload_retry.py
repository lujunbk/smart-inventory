import paramiko
import time
import os

def upload_with_retry():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    files_to_upload = [
        ("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py"),
        ("e:/aicx/yc/backend/services/inventory.py", "/root/yc_project/backend/services/inventory.py"),
        ("e:/aicx/yc/backend/services/prediction.py", "/root/yc_project/backend/services/prediction.py"),
        ("e:/aicx/yc/backend/services/product.py", "/root/yc_project/backend/services/product.py"),
    ]
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            print(f"Attempt {attempt + 1}...")
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(host, username=user, password=password, look_for_keys=False, allow_agent=False, timeout=20)
            
            sftp = ssh.open_sftp()
            for local_path, remote_path in files_to_upload:
                print(f"Uploading {local_path}...")
                sftp.put(local_path, remote_path)
            
            print("Restarting service...")
            ssh.exec_command("systemctl restart yc-backend")
            
            sftp.close()
            ssh.close()
            print("Successfully uploaded and restarted.")
            return True
        except Exception as e:
            print(f"Error: {e}")
            if attempt < max_retries - 1:
                print("Retrying in 5 seconds...")
                time.sleep(5)
    return False

if __name__ == "__main__":
    upload_with_retry()
