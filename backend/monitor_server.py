import paramiko

def monitor_server():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=15)
        
        cmds = {
            "System Uptime": "uptime",
            "Memory": "free -m",
            "Disk Space": "df -h",
            "Gunicorn Processes": "ps auxwf | grep gunicorn | grep -v grep",
            "Nginx Status": "systemctl status nginx --no-pager",
            "Backend Status": "systemctl status yc-backend --no-pager",
            "Recent Backend Log (Tail 100)": "journalctl -u yc-backend --no-pager -n 100",
            "Nginx Error Log": "tail -n 30 /var/log/nginx/error.log"
        }
        
        for title, cmd in cmds.items():
            print(f"\n{'='*20} {title} {'='*20}")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            print(stdout.read().decode())
            print(stderr.read().decode())
            
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    monitor_server()
