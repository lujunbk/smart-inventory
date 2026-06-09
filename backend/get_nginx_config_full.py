import paramiko

def get_config():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=10)
        
        stdin, stdout, stderr = ssh.exec_command("cat /etc/nginx/sites-enabled/default")
        print("--- NGINX CONFIG ---")
        print(stdout.read().decode())
        
        stdin, stdout, stderr = ssh.exec_command("cat /etc/nginx/nginx.conf | grep include")
        print("--- NGINX.CONF INCLUDES ---")
        print(stdout.read().decode())

        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_config()
