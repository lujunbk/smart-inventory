import paramiko
import os
import time
import socket

def deploy_all_fixes():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    files_to_transfer = [
        ("e:/aicx/yc/backend/api/prices.py", "/root/yc_project/backend/api/prices.py"),
        ("e:/aicx/yc/backend/services/prediction.py", "/root/yc_project/backend/services/prediction.py"),
        ("e:/aicx/yc/backend/services/inventory.py", "/root/yc_project/backend/services/inventory.py"),
        ("e:/aicx/yc/backend/services/product.py", "/root/yc_project/backend/services/product.py"),
        ("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py"),
        ("e:/aicx/yc/backend/requirements.txt", "/root/yc_project/backend/requirements.txt"),
    ]
    
    for attempt in range(3):
        print(f"Connection attempt {attempt+1} to {host}...")
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(30)
            sock.connect((host, 22))
            
            transport = paramiko.Transport(sock)
            transport.banner_timeout = 90
            transport.start_client()
            transport.auth_password(user, pw)
            
            if transport.is_authenticated():
                print("Authenticated!")
                sftp = paramiko.SFTPClient.from_transport(transport)
                
                for local, remote in files_to_transfer:
                    print(f"Uploading {local}...")
                    sftp.put(local, remote)
                
                sftp.close()
                
                print("Running commands...")
                channel = transport.open_session()
                cmd = "cd /root/yc_project/backend && ./venv/bin/pip install -r requirements.txt && systemctl restart yc-backend"
                channel.exec_command(cmd)
                
                time.sleep(3)
                transport.close()
                print("Deploy SUCCESS.")
                return True
        except Exception as e:
            print(f"Attempt {attempt+1} failed: {e}")
            time.sleep(5)
    return False

if __name__ == "__main__":
    deploy_all_fixes()
