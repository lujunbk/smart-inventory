import paramiko
import socket

def check_systemd_logs():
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
            # 1. 检查 CPU 负载和内存的具体数值
            channel = transport.open_session()
            channel.exec_command("uptime && free -h")
            print("Server Stats:")
            print(channel.makefile().read().decode())
            
            # 2. 查看后台服务的最近日志 (由 systemd 管理)
            channel = transport.open_session()
            channel.exec_command("journalctl -u yc-backend -n 100 --no-pager")
            print("\nBackend Service Logs:")
            print(channel.makefile().read().decode())
            
            # 3. 检查是否有磁盘写满的情况
            channel = transport.open_session()
            channel.exec_command("df -h /")
            print("\nDisk Space:")
            print(channel.makefile().read().decode())
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_systemd_logs()
