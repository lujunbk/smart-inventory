import paramiko
import logging

logging.basicConfig(level=logging.DEBUG)

def try_upload_one():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        print("Connecting...")
        # Try different banner exchange settings
        client.connect(host, username=user, password=password, 
                       timeout=20, banner_timeout=40, 
                       allow_agent=False, look_for_keys=False)
        print("Connected!")
        sftp = client.open_sftp()
        sftp.put("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py")
        print("Uploaded purchases.py")
        client.exec_command("systemctl restart yc-backend")
        print("Restarted service")
        client.close()
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    try_upload_one()
