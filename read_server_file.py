import paramiko

def read_file():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(host, username=user, password=password)
    
    stdin, stdout, stderr = ssh.exec_command('cat /root/yc_project/backend/api/products.py')
    content = stdout.read().decode()
    
    # Save to a temporary file locally for viewing
    with open('server_products_py.txt', 'w', encoding='utf-8') as f:
        f.write(content)
    
    ssh.close()
    print("File read successfully.")

if __name__ == "__main__":
    read_file()
