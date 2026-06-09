import paramiko
import os

def final_upload():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, username=user, password=password, look_for_keys=False, allow_agent=False, timeout=10)
    
    sftp = ssh.open_sftp()
    
    files_to_upload = [
        ("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py"),
        ("e:/aicx/yc/backend/services/inventory.py", "/root/yc_project/backend/services/inventory.py"),
        ("e:/aicx/yc/backend/services/prediction.py", "/root/yc_project/backend/services/prediction.py"),
        ("e:/aicx/yc/backend/services/product.py", "/root/yc_project/backend/services/product.py"),
    ]
    
    for local_path, remote_path in files_to_upload:
        print(f"Uploading {local_path} to {remote_path}...")
        sftp.put(local_path, remote_path)
        
    print("Restarting yc-backend service...")
    ssh.exec_command("systemctl restart yc-backend")
    
    sftp.close()
    ssh.close()
    print("Done.")

if __name__ == "__main__":
    final_upload()
