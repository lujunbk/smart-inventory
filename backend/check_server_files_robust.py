import paramiko

def check_files():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=10)
        
        target_path = "/var/www/yc_project/assets"
        files_to_check = [
            "Inventory-b0HE8vmz.js",
            "index-DChoY_BP.js",
            "install-BGnVOSHM.js"
        ]
        
        print(f"--- Checking files in {target_path} ---")
        for f in files_to_check:
            stdin, stdout, stderr = ssh.exec_command(f"ls -l {target_path}/{f}")
            out = stdout.read().decode().strip()
            err = stderr.read().decode().strip()
            if out:
                print(f"SUCCESS: {out}")
            else:
                print(f"FAILURE: {f} not found. Error: {err}")
        
        # 检查目录中的所有文件数量
        stdin, stdout, stderr = ssh.exec_command(f"ls {target_path} | wc -l")
        print(f"Total files in assets: {stdout.read().decode().strip()}")
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_files()
