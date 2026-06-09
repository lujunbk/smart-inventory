import paramiko
import os
import zipfile
import time
from scp import SCPClient

# 服务器配置
HOST = "38.76.202.50"
USERNAME = "root"
PASSWORD = "wqCmLQKoVr70"
REMOTE_DIR = "/root/yc_project"

# 本地路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
FRONTEND_DIST = os.path.join(BASE_DIR, "frontend", "dist")

def zip_directory(dir_path, zip_name, excludes=None):
    if excludes is None:
        excludes = []
    print(f"Zipping {dir_path} into {zip_name}...")
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(dir_path):
            # 排除文件夹
            dirs[:] = [d for d in dirs if d not in excludes and not d.startswith('.')]
            for file in files:
                if any(file.endswith(ext) for ext in ['.db', '.pyc', '.log', '.zip']):
                    continue
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, dir_path)
                zipf.write(file_path, arcname)
    print(f"Created {zip_name}")

def deploy():
    # 1. 准备压缩包
    backend_zip = "backend.zip"
    frontend_zip = "frontend_dist.zip"
    
    zip_directory(BACKEND_DIR, backend_zip, excludes=['__pycache__', 'venv', '.git', '.env'])
    zip_directory(FRONTEND_DIST, frontend_zip)

    try:
        # 2. 连接服务器
        print(f"Connecting to {HOST}...")
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(HOST, username=USERNAME, password=PASSWORD)
        
        scp = SCPClient(ssh.get_transport())
        
        # 3. 创建目录并上传
        print("Creating remote directory and uploading files...")
        ssh.exec_command(f"mkdir -p {REMOTE_DIR}/backend {REMOTE_DIR}/frontend_dist")
        scp.put(backend_zip, f"{REMOTE_DIR}/backend.zip")
        scp.put(frontend_zip, f"{REMOTE_DIR}/frontend_dist.zip")
        # 上传 .env 示例作为基础代码，或直接同步当前 .env (注意安全性)
        if os.path.exists(os.path.join(BACKEND_DIR, ".env")):
            scp.put(os.path.join(BACKEND_DIR, ".env"), f"{REMOTE_DIR}/backend/.env")

        # 4. 远程解压与环境配置
        print("Unzipping and configuring environment...")
        commands = [
            f"cd {REMOTE_DIR} && unzip -o backend.zip -d backend/ && unzip -o frontend_dist.zip -d frontend_dist/",
            "apt update && apt install -y python3-venv python3-pip nginx unzip",
            f"cd {REMOTE_DIR}/backend && python3 -m venv venv && ./venv/bin/pip install --upgrade pip && ./venv/bin/pip install -r requirements.txt",
        ]
        
        for cmd in commands:
            print(f"Executing: {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            # 等待完成并打印输出
            exit_status = stdout.channel.recv_exit_status()
            if exit_status != 0:
                print(f"Command failed with status {exit_status}")
                print(stderr.read().decode())
                # 如果是依赖安装失败，可能需要继续
        
        # 5. 配置 Systemd 服务
        print("Configuring systemd service...")
        service_content = f"""[Unit]
Description=YC Project Backend (FastAPI)
After=network.target

[Service]
User=root
WorkingDirectory={REMOTE_DIR}/backend
ExecStart={REMOTE_DIR}/backend/venv/bin/gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 127.0.0.1:8000
Restart=always

[Install]
WantedBy=multi-user.target
"""
        ssh.exec_command(f"echo '{service_content}' > /etc/systemd/system/yc-backend.service")
        ssh.exec_command("systemctl daemon-reload && systemctl enable yc-backend && systemctl restart yc-backend")

        # 6. 配置 Nginx
        print("Configuring Nginx...")
        nginx_conf = f"""
server {{
    listen 80;
    server_name _;

    location / {{
        root {REMOTE_DIR}/frontend_dist;
        index index.html;
        try_files $uri $uri/ /index.html;
    }}

    location /api/ {{
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }}
}}
"""
        ssh.exec_command(f"echo '{nginx_conf}' > /etc/nginx/sites-available/yc_app")
        ssh.exec_command("ln -sf /etc/nginx/sites-available/yc_app /etc/nginx/sites-enabled/default")
        ssh.exec_command("nginx -t && systemctl restart nginx")

        print("\nDeployment Successful!")
        print(f"Front-end: http://{HOST}")
        print(f"Back-end API: http://{HOST}/api/docs")
        
        ssh.close()
        
    except Exception as e:
        print(f"Deployment Error: {e}")
    finally:
        # 清理本地临时文件
        if os.path.exists(backend_zip): os.remove(backend_zip)
        if os.path.exists(frontend_zip): os.remove(frontend_zip)

if __name__ == "__main__":
    deploy()
