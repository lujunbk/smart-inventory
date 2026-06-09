import paramiko

host = "38.76.202.50"
user = "root"
password = "wqCmLQKoVr70"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
try:
    ssh.connect(host, username=user, password=password, timeout=10)
    print("Connected")
    sftp = ssh.open_sftp()
    sftp.put("e:/aicx/yc/backend/api/purchases.py", "/root/yc_project/backend/api/purchases.py")
    sftp.put("e:/aicx/yc/backend/services/inventory.py", "/root/yc_project/backend/services/inventory.py")
    sftp.put("e:/aicx/yc/backend/services/prediction.py", "/root/yc_project/backend/services/prediction.py")
    print("Uploaded")
    ssh.exec_command("systemctl restart yc-backend")
    print("Restarted")
    sftp.close()
    ssh.close()
except Exception as e:
    print(f"Error: {e}")
