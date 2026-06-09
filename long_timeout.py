import paramiko

def super_long_timeout():
    host = "38.76.202.50"
    user = "root"
    password = "wqCmLQKoVr70"
    
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        print("Connecting with 120s banner timeout...")
        client.connect(host, username=user, password=password, 
                       timeout=30, banner_timeout=120)
        print("Connected!")
        sftp = client.open_sftp()
        sftp.put("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py")
        print("Uploaded.")
        client.exec_command("systemctl restart yc-backend")
        print("Restarted.")
        client.close()
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    super_long_timeout()
