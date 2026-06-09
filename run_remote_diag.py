import paramiko
import os

def run_diag():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, username=user, password=password)
    
    sftp = ssh.open_sftp()
    sftp.put('e:/aicx/yc/diag_all.py', '/root/yc_project/backend/diag_all.py')
    sftp.close()
    
    print("Running diagnosis on server...")
    stdin, stdout, stderr = ssh.exec_command('cd /root/yc_project/backend && ./venv/bin/python diag_all.py')
    out = stdout.read().decode()
    err = stderr.read().decode()
    
    print("--- STDOUT ---")
    print(out)
    print("--- STDERR ---")
    print(err)
    
    ssh.close()

if __name__ == "__main__":
    run_diag()
