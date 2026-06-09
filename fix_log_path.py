import paramiko

def fix_log_path():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, username=user, password=password)
    
    # 修改 main.py 中的日志路径为绝对路径
    cmd = "sed -i 's/open(\"error_debug.log\"/open(\"\/root\/yc_project\/backend\/error_debug.log\"/g' /root/yc_project/backend/main.py"
    ssh.exec_command(cmd)
    ssh.exec_command("systemctl restart yc-backend")
    ssh.close()
    print("Log path fixed and service restarted.")

if __name__ == "__main__":
    fix_log_path()
