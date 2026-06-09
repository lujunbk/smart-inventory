import paramiko

def get_logs(host, port, username, password):
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, port, username, password)
    
    # 查找 traceback
    cmd = "journalctl -u yc-backend -n 200 --no-pager | grep -C 5 'Traceback'"
    stdin, stdout, stderr = ssh.exec_command(cmd)
    output = stdout.read().decode()
    if output:
        print("Found Traceback:")
        print(output)
    else:
        print("No Traceback found with grep. Showing last 50 lines of logs:")
        stdin, stdout, stderr = ssh.exec_command("journalctl -u yc-backend -n 50 --no-pager")
        print(stdout.read().decode())
    
    ssh.close()

if __name__ == "__main__":
    get_logs("38.76.202.50", 22, "root", "wqCmLQKoVr70")
