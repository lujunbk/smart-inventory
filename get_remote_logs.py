import paramiko
import sys

def run_remote_command(host, user, password, command):
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=password, timeout=10, banner_timeout=60)
        
        print(f"Executing: {command}")
        stdin, stdout, stderr = ssh.exec_command(command)
        out = stdout.read().decode().strip()
        err = stderr.read().decode().strip()
        
        if out:
            print("--- STDOUT ---")
            print(out)
        if err:
            print("--- STDERR ---")
            print(err)
            
        ssh.close()
        return out, err
    except Exception as e:
        print(f"Error: {e}")
        return None, str(e)

if __name__ == "__main__":
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    # 获取带报错详情的日志
    run_remote_command(host, user, password, "journalctl -u yc-backend | grep -C 30 '/parse-file' | tail -n 100")
