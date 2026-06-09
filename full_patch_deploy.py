import paramiko
import os
import zipfile
import time
import socket
from scp import SCPClient

def full_patch_deploy():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    remote_base = "/root/yc_project"
    
    # 1. 准备后端补丁包 (只包含核心代码)
    # 不包括 venv, __pycache__, logs 等
    local_backend = "e:/aicx/yc/backend"
    backend_zip = "backend_patch.zip"
    print(f"Zipping backend core from {local_backend}...")
    with zipfile.ZipFile(backend_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(local_backend):
            dirs[:] = [d for d in dirs if d not in ['venv', '__pycache__', 'logs', '.git', '.pytest_cache']]
            for file in files:
                if file.endswith(('.py', '.txt', '.csv', '.env.example')):
                    full_path = os.path.join(root, file)
                    z.write(full_path, os.path.relpath(full_path, local_backend))
    
    # 2. 准备前端包 (dist 下的内容)
    local_dist = "e:/aicx/yc/frontend/dist"
    frontend_zip = "frontend_dist_new.zip"
    print(f"Zipping frontend dist from {local_dist}...")
    with zipfile.ZipFile(frontend_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(local_dist):
            for file in files:
                full_path = os.path.join(root, file)
                z.write(full_path, os.path.relpath(full_path, local_dist))
                
    # 3. 上传并部署
    try:
        print(f"Connecting to {host}...")
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, banner_timeout=90)
        
        scp = SCPClient(ssh.get_transport())
        
        print("Uploading backend_patch.zip...")
        scp.put(backend_zip, f"{remote_base}/backend_patch.zip")
        print("Uploading frontend_dist_new.zip...")
        scp.put(frontend_zip, f"{remote_base}/frontend_dist_new.zip")
        
        # 4. 远程解压与服务重启
        # 我们解压后端到现有目录，保留 venv
        # 我们解压前端到专用目录
        print("Executing remote deployment commands...")
        cmds = [
            f"cd {remote_base} && unzip -o backend_patch.zip -d backend/",
            f"cd {remote_base} && unzip -o frontend_dist_new.zip -d frontend_dist/",
            f"cd {remote_base}/backend && ./venv/bin/pip install -r requirements.txt",
            "systemctl restart yc-backend",
            "systemctl restart nginx",
            "systemctl status yc-backend --no-pager | head -n 5"
        ]
        
        for cmd in cmds:
            print(f"> {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            stdout.channel.recv_exit_status()
            
        print("\nDeployment completed successfully!")
        ssh.close()
        
    except Exception as e:
        print(f"Error during deployment: {e}")
    finally:
        # Cleanup
        if os.path.exists(backend_zip): os.remove(backend_zip)
        if os.path.exists(frontend_zip): os.remove(frontend_zip)

if __name__ == "__main__":
    full_patch_deploy()
