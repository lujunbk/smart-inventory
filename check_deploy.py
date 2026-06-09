import paramiko
import socket

def check_deploy_v2():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(30)
        sock.connect((host, 22))
        
        transport = paramiko.Transport(sock)
        transport.banner_timeout = 90
        transport.start_client()
        transport.auth_password(user, pw)
        
        if transport.is_authenticated():
            # 1. 检查是否有 seen_containers
            channel = transport.open_session()
            channel.exec_command("grep -c 'seen_containers' /root/yc_project/backend/services/inventory.py")
            out = channel.makefile().read().decode().strip()
            print(f"seen_containers count: {out}")
            
            # 2. 检查是否有 _match_product (新代码标志)
            channel = transport.open_session()
            channel.exec_command("grep -c '_match_product' /root/yc_project/backend/api/purchases.py")
            out = channel.makefile().read().decode().strip()
            print(f"_match_product count: {out}")
            
            # 3. 检查 inventory.py 第 152-170 行 (解析核心区域)
            channel = transport.open_session()
            channel.exec_command("sed -n '150,170p' /root/yc_project/backend/services/inventory.py")
            out = channel.makefile().read().decode()
            print(f"inventory.py lines 150-170:\n{out}")
            
            # 4. 重启后端确保生效
            channel = transport.open_session()
            channel.exec_command("systemctl restart yc-backend && echo 'RESTARTED OK'")
            import time
            time.sleep(3)
            out = channel.makefile().read().decode().strip()
            print(f"Restart: {out}")
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_deploy_v2()
