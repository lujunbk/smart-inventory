import paramiko
import os
import time

def verify_server_frontend():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, banner_timeout=90)
        
        # 1. 检查根目录配置和 index.html
        cmds = [
            "ls -la /root/yc_project/frontend_dist",
            "cat /root/yc_project/frontend_dist/index.html | head -n 10",
            "cat /etc/nginx/sites-enabled/default"
        ]
        
        for cmd in cmds:
            print(f"\n>>>> EXECUTING: {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            print(stdout.read().decode())
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    verify_server_frontend()
