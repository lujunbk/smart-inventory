import paramiko

def get_full_logs():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=15, banner_timeout=90)
        
        # 获取最后 100 行日志，重点看 error
        stdin, stdout, stderr = ssh.exec_command("journalctl -u yc-backend -n 100 --no-pager")
        logs = stdout.read().decode()
        print("\n--- Backend Logs (Last 100) ---\n" + logs)
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_full_logs()
