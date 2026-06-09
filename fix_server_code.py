import paramiko
import os

def upload_file(local_path, remote_path, host, user, password):
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=password)
        
        sftp = ssh.open_sftp()
        print(f"Uploading {local_path} to {remote_path}...")
        sftp.put(local_path, remote_path)
        sftp.close()
        
        # Restart the service
        print("Restarting yc-backend...")
        ssh.exec_command("systemctl restart yc-backend")
        ssh.close()
        print("Done!")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    local_file = "e:/aicx/yc/backend/api/products.py"
    remote_file = "/root/yc_project/backend/api/products.py"
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    upload_file(local_file, remote_file, host, user, password)
