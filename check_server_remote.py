import paramiko
import sys

def check_server(ip, username, password):
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(ip, username=username, password=password)
        
        commands = [
            "lsb_release -a || cat /etc/os-release",
            "python3 --version",
            "node -v",
            "nginx -v",
            "mysql --version",
            "df -h /"
        ]
        
        for cmd in commands:
            print(f"--- Running: {cmd} ---")
            stdin, stdout, stderr = ssh.exec_command(cmd)
            out = stdout.read().decode().strip()
            err = stderr.read().decode().strip()
            if out: print(out)
            if err: print(f"Error/Stderr: {err}")
            
        ssh.close()
    except Exception as e:
        print(f"Failed to connect: {e}")
        sys.exit(1)

if __name__ == "__main__":
    check_server("38.76.202.50", "root", "wqCmLQKoVr70")
