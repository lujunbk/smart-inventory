import paramiko
import os
import time
import socket

def check_server_v2():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    print(f"Connecting to {host} (Robust mode)...")
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        # Try different banner timeouts and connect timeouts
        ssh.connect(host, username=user, password=pw, timeout=30, banner_timeout=90)
        print("Connected!")
        
        stdin, stdout, stderr = ssh.exec_command("cat /etc/nginx/sites-enabled/default")
        print("\n--- Nginx Config ---\n" + stdout.read().decode())
        
        stdin, stdout, stderr = ssh.exec_command("ls -la /root/yc_project")
        print("\n--- Project Dir Layout ---\n" + stdout.read().decode())
        
        ssh.close()
        return True
    except Exception as e:
        print(f"Connection failed: {e}")
    return False

if __name__ == "__main__":
    check_server_v2()
