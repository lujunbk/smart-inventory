import paramiko
import os
import time
import socket

def check_server_v3():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=30, banner_timeout=90)
        
        # 逐个命令获取输出
        cmds = [
            "ls -la /root/yc_project",
            "ls -la /root/yc_project/backend",
            "cat /etc/nginx/sites-enabled/default"
        ]
        
        for cmd in cmds:
            print(f"\n>>>> EXECUTING: {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            out = stdout.read().decode()
            print(out)
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_server_v3()
