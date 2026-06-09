import paramiko
import socket

def check_server_processes():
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
            # 检查 gunicorn 进程数和资源占用
            channel.exec_command("ps aux | grep gunicorn | grep -v grep")
            print("Gunicorn Processes:")
            print(channel.makefile().read().decode())
            
            # 查看系统平均负载
            channel = transport.open_session()
            channel.exec_command("cat /proc/loadavg")
            print("\nLoad Avg:")
            print(channel.makefile().read().decode())
            
            # 查看内存使用情况
            channel = transport.open_session()
            channel.exec_command("free -h")
            print("\nMemory:")
            print(channel.makefile().read().decode())
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_server_processes()
