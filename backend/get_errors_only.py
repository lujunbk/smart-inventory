import paramiko

def get_errors():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=15)
        
        # 排除掉常见的 SQL echo 内容，寻找真正的异常
        cmd = "journalctl -u yc-backend -n 1000 --no-pager | grep -v 'SELECT' | grep -v 'INSERT' | grep -v 'UPDATE' | grep -v 'DELETE' | grep -i -A 20 'Exception\\|Traceback\\|Error'"
        
        print("\n--- Potential Error Logs ---")
        stdin, stdout, stderr = ssh.exec_command(cmd)
        print(stdout.read().decode())
        
        # 检查 mysql 状态
        print("\n--- MySQL Status ---")
        stdin, stdout, stderr = ssh.exec_command("systemctl status mysql --no-pager")
        print(stdout.read().decode())
        
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_errors()
