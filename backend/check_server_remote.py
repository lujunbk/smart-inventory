import paramiko
import os
import time
import socket

def check_server():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    print(f"Connecting to {host}...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(20)
        sock.connect((host, 22))
        
        transport = paramiko.Transport(sock)
        transport.banner_timeout = 60
        transport.start_client()
        transport.auth_password(user, pw)
        
        if transport.is_authenticated():
            print("Authenticated!")
            channel = transport.open_session()
            # 获取 nginx 配置
            channel.exec_command("cat /etc/nginx/sites-enabled/default")
            output = channel.makefile().read().decode()
            print("\n--- Nginx Config ---\n" + output)
            
            # 检查项目目录
            channel2 = transport.open_session()
            channel2.exec_command("ls -R /root/yc_project | head -n 20")
            output2 = channel2.makefile().read().decode()
            print("\n--- Project Dir Layout ---\n" + output2)
            
            transport.close()
            return True
        else:
            print("Auth failed.")
            transport.close()
    except Exception as e:
        print(f"Failed: {e}")
    return False

if __name__ == "__main__":
    check_server()
