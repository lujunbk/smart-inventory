import paramiko
import os

def deploy_config_fix():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    # 包含刚才修改的 config.py
    files = [
        ("e:/aicx/yc/backend/config.py", "/root/yc_project/backend/config.py")
    ]
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=10)
        
        sftp = ssh.open_sftp()
        for local, remote in files:
            print(f"Uploading {local} to {remote}...")
            sftp.put(local, remote)
        sftp.close()
        
        print("Restarting yc-backend...")
        ssh.exec_command("systemctl restart yc-backend")
        ssh.close()
        print("Config fix (debug=False) deployed.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    deploy_config_fix()
