import paramiko

def debug_server():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=15, banner_timeout=90)
        
        # 1. 查找最新的 Traceback
        print("\n--- Latest Tracebacks ---")
        stdin, stdout, stderr = ssh.exec_command("journalctl -u yc-backend --no-pager | grep -B 5 -A 20 'Traceback' | tail -n 50")
        print(stdout.read().decode())
        
        # 2. 检查 Nginx 错误
        print("\n--- Nginx Error Log ---")
        stdin, stdout, stderr = ssh.exec_command("tail -n 20 /var/log/nginx/error.log")
        print(stdout.read().decode())
        
        # 3. 检查系统资源
        print("\n--- Resource Usage ---")
        stdin, stdout, stderr = ssh.exec_command("top -b -n 1 | head -n 20")
        print(stdout.read().decode())
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_server()
