import paramiko
import os
import time

def robust_deploy():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    local_file = "e:/aicx/yc/backend/api/purchases.py"
    remote_file = "/root/yc_project/backend/api/purchases.py"
    
    import socket
    print(f"Connecting to {host} via Transport...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(20)
        sock.connect((host, 22))
        
        transport = paramiko.Transport(sock)
        transport.banner_timeout = 60
        # Start client
        transport.start_client()
        
        # Auth
        transport.auth_password(user, pw)
        if transport.is_authenticated():
            print("Authenticated!")
            sftp = paramiko.SFTPClient.from_transport(transport)
            print(f"Uploading {local_file}...")
            sftp.put(local_file, remote_file)
            sftp.close()
            
            # Restart
            channel = transport.open_session()
            channel.exec_command("systemctl restart yc-backend")
            print("Restart signal sent.")
            transport.close()
            return True
        else:
            print("Auth failed.")
            transport.close()
    except Exception as e:
        print(f"Failed: {e}")
        # Explicitly close socket if it exists
        if 'transport' in locals(): transport.close()
    return False

if __name__ == "__main__":
    robust_deploy()
