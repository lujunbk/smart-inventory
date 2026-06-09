import paramiko

def deploy_nginx():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    local_conf = "e:/aicx/yc/backend/nginx_config_optimized.conf"
    remote_conf = "/etc/nginx/sites-available/default"
    
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=pw, timeout=10)
        
        sftp = ssh.open_sftp()
        print(f"Uploading {local_conf} to {remote_conf}...")
        sftp.put(local_conf, remote_conf)
        sftp.close()
        
        print("Testing Nginx config...")
        stdin, stdout, stderr = ssh.exec_command("nginx -t")
        err = stderr.read().decode()
        if "test is successful" in err:
            print("Nginx config test successful. Reloading Nginx...")
            ssh.exec_command("systemctl reload nginx")
            print("Nginx reloaded.")
        else:
            print(f"Nginx config test FAILED:\n{err}")
            
        ssh.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    deploy_nginx()
