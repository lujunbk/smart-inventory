import paramiko
import socket

def check_server_health():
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
            # 检查内存、CPU 和 磁盘 IO，查看是否有僵死或高耗能进程
            cmd = "top -bn1 | head -n 20 && df -h && free -m && ps aux --sort=-%cpu | head -n 10"
            channel.exec_command(cmd)
            output = channel.makefile().read().decode()
            print("Server Health Check:")
            print(output)
            
            # 检查后端日志中的慢查询或错误
            channel = transport.open_session()
            cmd = "tail -n 100 /root/yc_project/backend/app.log 2>/dev/null || echo 'No log file found'"
            channel.exec_command(cmd)
            output = channel.makefile().read().decode()
            print("\nBackend Logs (last 100 lines):")
            print(output)
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_server_health()
