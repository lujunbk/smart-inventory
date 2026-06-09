import paramiko
import os

def fix_deploy():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, banner_timeout=90)
        
        print("Cleaning up old frontend files...")
        # 1. 清理目录
        ssh.exec_command("rm -rf /root/yc_project/frontend_dist/*")
        ssh.exec_command("rm -rf /var/www/yc_project/*")
        
        # 2. 重新解压最新的包
        print("Re-extracting latest frontend zip...")
        ssh.exec_command("unzip -o /root/yc_project/frontend_dist_new.zip -d /root/yc_project/frontend_dist/")
        
        # 3. 复制到 nginx root 目录并确保权限
        print("Copying to Nginx root...")
        ssh.exec_command("cp -r /root/yc_project/frontend_dist/* /var/www/yc_project/")
        ssh.exec_command("chmod -R 777 /var/www/yc_project") # 粗暴但有效，后续可优化
        
        # 4. 重启 Nginx
        print("Restarting Nginx...")
        ssh.exec_command("systemctl restart nginx")
        
        # 5. 打印对比信息
        print("\nVerifying index.html on server:")
        _, stdout, _ = ssh.exec_command("ls -l /var/www/yc_project/index.html")
        print(stdout.read().decode())
        
        ssh.close()
        print("Fix completed!")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    fix_deploy()
