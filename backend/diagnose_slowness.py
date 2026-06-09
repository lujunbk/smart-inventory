import paramiko

def diagnose():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=15)
        
        # 1. 检查 Nginx 访问日志，查看响应时间
        print("\n--- Nginx Access Logs (Last 20) ---")
        # $request_time $upstream_response_time (如果配置了)
        stdin, stdout, stderr = ssh.exec_command("tail -n 20 /var/log/nginx/access.log")
        print(stdout.read().decode())
        
        # 2. 检查后端进程 CPU/内存实时变化
        print("\n--- Process Activity (Top) ---")
        stdin, stdout, stderr = ssh.exec_command("top -b -n 1 | head -n 30")
        print(stdout.read().decode())
        
        # 3. 获取最近的完整后端日志（不带过滤，看上下文）
        print("\n--- Raw Backend Logs (Last 50) ---")
        stdin, stdout, stderr = ssh.exec_command("journalctl -u yc-backend -n 50 --no-pager")
        print(stdout.read().decode())
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    diagnose()
