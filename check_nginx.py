import paramiko
import socket

def check_nginx():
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
            # 查找 nginx 配置位置并检查是否有 client_max_body_size
            cmd = "nginx -T | grep -i 'client_max_body_size' || echo 'Not found'"
            channel.exec_command(cmd)
            output = channel.makefile().read().decode()
            print("Current settings:")
            print(output)
            
            # 列出 nginx 配置文件
            channel = transport.open_session()
            channel.exec_command("ls /etc/nginx/sites-enabled/ /etc/nginx/conf.d/")
            output = channel.makefile().read().decode()
            print("Config files:")
            print(output)
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_nginx()
