import paramiko
import os
import zipfile

def deploy_frontend():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    local_dist = "e:/aicx/yc/frontend/dist"
    remote_zip = "/root/yc_project/frontend_dist.zip"
    remote_dir = "/var/www/yc_project"
    
    print("Zipping dist...")
    if not os.path.exists(local_dist):
        print(f"Error: {local_dist} not found. Run npm run build first.")
        return
        
    with zipfile.ZipFile("frontend_dist.zip", 'w', zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(local_dist):
            for file in files:
                full_path = os.path.join(root, file)
                z.write(full_path, os.path.relpath(full_path, local_dist))
    
    print("Uploading...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=pw, banner_timeout=60)
        sftp = client.open_sftp()
        sftp.put("frontend_dist.zip", remote_zip)
        
        print(f"Extracting to {remote_dir}...")
        # 清理旧文件并解压
        client.exec_command(f"mkdir -p {remote_dir} && rm -rf {remote_dir}/* && unzip -o {remote_zip} -d {remote_dir}")
        print("Done!")
        client.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    deploy_frontend()
