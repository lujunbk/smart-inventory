import paramiko

def check_server_code():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, username=user, password=password)
    
    print("Checking for StoreService in /root/yc_project/backend/api/products.py...")
    stdin, stdout, stderr = ssh.exec_command('grep -n "StoreService" /root/yc_project/backend/api/products.py')
    print(stdout.read().decode())
    
    ssh.close()

if __name__ == "__main__":
    check_server_code()
