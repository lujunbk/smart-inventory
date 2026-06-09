import paramiko
import os
import time

def deploy_hotfix():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    files = [
        ("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py"),
        ("e:/aicx/yc/backend/services/inventory.py", "/root/yc_project/backend/services/inventory.py")
    ]
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, banner_timeout=90)
        
        sftp = ssh.open_sftp()
        for local, remote in files:
            print(f"Uploading {local} to {remote}...")
            sftp.put(local, remote)
        sftp.close()
        
        print("Restarting yc-backend...")
        ssh.exec_command("systemctl restart yc-backend")
        
        time.sleep(2)
        print("Checking service status...")
        stdin, stdout, stderr = ssh.exec_command("systemctl status yc-backend --no-pager | head -n 5")
        print(stdout.read().decode())
        
        ssh.close()
        print("Hotfix deployed successfully!")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    deploy_hotfix()
