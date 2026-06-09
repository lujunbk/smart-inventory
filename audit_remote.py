import paramiko
import socket

def check_remote_file_full():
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
            channel = transport.open_session()
            # 检查远程文件 Purchases.vue 是否包含 'orderLimit' 或 'limit-setter'
            cmd = "grep -E 'orderLimit|limit-setter|detailSearchKeyword' /root/yc_project/frontend/src/views/Purchases.vue || echo 'NO_MATCH'"
            channel.exec_command(cmd)
            output = channel.makefile().read().decode()
            print("Grep results for new features:")
            print(output)
            
            # 检查远程 nginx 配置中的 client_max_body_size
            channel = transport.open_session()
            cmd = "grep -i 'client_max_body_size' /etc/nginx/sites-enabled/default || echo 'NOT_SET'"
            channel.exec_command(cmd)
            output = channel.makefile().read().decode()
            print("\nNginx client_max_body_size settings:")
            print(output)
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_remote_file_full()
