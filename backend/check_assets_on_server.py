import paramiko

def verify_assets():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=10, banner_timeout=90)
        
        # 检查 assets 目录下的文件
        print("\n--- Listing /var/www/yc_project/assets ---")
        stdin, stdout, stderr = ssh.exec_command("ls -lh /var/www/yc_project/assets | head -n 50")
        print(stdout.read().decode())
        
        # 检查是否有特定的文件
        target_files = ["Inventory-b0HE8vmz.js", "Products-DU5D29Ws.js", "index-DChoY_BP.js"]
        for f in target_files:
            stdin, stdout, stderr = ssh.exec_command(f"ls /var/www/yc_project/assets/{f}")
            res = stdout.read().decode().strip()
            if res:
                print(f"Found: {f}")
            else:
                print(f"MISSING: {f}")
        
        # 检查 Nginx 配置中是否有影响 Cache 或 CORS 的设置
        print("\n--- Nginx Config ---")
        stdin, stdout, stderr = ssh.exec_command("cat /etc/nginx/sites-enabled/default")
        print(stdout.read().decode())
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    verify_assets()
