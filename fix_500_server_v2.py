import paramiko
import time

def execute_fix():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    commands = [
        "sed -i '/[[:space:]]from services.store import StoreService/d' /root/yc_project/backend/api/products.py",
        "grep -q 'from services.store import StoreService' /root/yc_project/backend/api/products.py || sed -i '20i from services.store import StoreService' /root/yc_project/backend/api/products.py",
        "systemctl restart yc-backend",
        "echo 'SUCCESS'"
    ]
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        print("Connecting...")
        ssh.connect(host, username=user, password=password, timeout=30, look_for_keys=False, allow_agent=False)
        print("Connected!")
        
        for cmd in commands:
            print(f"Executing: {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            stdout.channel.recv_exit_status() # Wait for completion
            
        ssh.close()
        print("Fix complete.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    execute_fix()
