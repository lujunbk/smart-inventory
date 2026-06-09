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
        "echo 'Fix executed and service restarted.'"
    ]
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=password, timeout=10)
        
        for cmd in commands:
            print(f"Executing: {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            out = stdout.read().decode().strip()
            err = stderr.read().decode().strip()
            if out: print(f"OUT: {out}")
            if err: print(f"ERR: {err}")
            
        # Verify the file content briefly
        print("Verifying imports in products.py (top 25 lines):")
        stdin, stdout, stderr = ssh.exec_command("head -n 25 /root/yc_project/backend/api/products.py")
        print(stdout.read().decode())
        
        ssh.close()
        print("Successfully finished fix!")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    execute_fix()
