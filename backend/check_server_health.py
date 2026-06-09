import paramiko

def check_server_health():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=10, banner_timeout=60)
        
        cmds = [
            "uptime",
            "free -h",
            "df -h /",
            "journalctl -u yc-backend -n 100 --no-pager",
            "tail -n 50 /var/log/nginx/error.log",
            "ps aux | grep gunicorn | grep -v grep"
        ]
        
        for cmd in cmds:
            print(f"\n>>>> {cmd}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            print(stdout.read().decode())
            print(stderr.read().decode())
            
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_server_health()
