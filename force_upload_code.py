import paramiko
import os

def force_upload():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, username=user, password=password)
    
    # 彻底删除旧文件
    print("Deleting old file...")
    ssh.exec_command('rm -f /root/yc_project/backend/api/products.py')
    
    # 上传新文件
    print("Uploading fresh file...")
    sftp = ssh.open_sftp()
    sftp.put('e:/aicx/yc/backend/api/products.py', '/root/yc_project/backend/api/products.py')
    sftp.close()
    
    # 再次检查文件内容中的 imports
    print("Verifying content (imports)...")
    stdin, stdout, stderr = ssh.exec_command('grep "import StoreService" /root/yc_project/backend/api/products.py')
    print(f"Local imports found (should be empty): {stdout.read().decode()}")
    
    # 重启服务
    print("Restarting service...")
    ssh.exec_command('systemctl restart yc-backend')
    ssh.close()
    print("Force upload complete!")

if __name__ == "__main__":
    force_upload()
