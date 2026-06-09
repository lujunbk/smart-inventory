import paramiko
import os
import zipfile

# 服务器配置
HOST = "38.76.202.50"
USERNAME = "root"
PASSWORD = "wqCmLQKoVr70"
REMOTE_DIR = "/root/yc_project"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")

def zip_directory(dir_path, zip_name, excludes=None):
    if excludes is None:
        excludes = []
    print(f"Zipping {dir_path} into {zip_name}...")
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(dir_path):
            dirs[:] = [d for d in dirs if d not in excludes and not d.startswith('.')]
            for file in files:
                if any(file.endswith(ext) for ext in ['.db', '.pyc', '.log', '.zip']):
                    continue
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, dir_path)
                zipf.write(file_path, arcname)

def deploy():
    backend_zip = "backend_update.zip"
    zip_directory(BACKEND_DIR, backend_zip, excludes=['__pycache__', 'venv', '.git', '.env'])

    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(HOST, username=USERNAME, password=PASSWORD, banner_timeout=60)
        
        sftp = ssh.open_sftp()
        print(f"Uploading {backend_zip}...")
        sftp.put(backend_zip, f"{REMOTE_DIR}/backend_update.zip")
        sftp.close()

        print("Updating backend files...")
        ssh.exec_command(f"unzip -o {REMOTE_DIR}/backend_update.zip -d {REMOTE_DIR}/backend/")
        
        print("Restarting backend service...")
        ssh.exec_command("systemctl restart yc-backend")
        
        print("Backend Deployment Successful!")
        ssh.close()
        
    finally:
        if os.path.exists(backend_zip): os.remove(backend_zip)

if __name__ == "__main__":
    deploy()
