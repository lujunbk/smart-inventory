import paramiko
import socket

def check_remote_file():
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
            # 检查远程文件的前 100 行
            cmd = "head -n 1250 /root/yc_project/frontend/src/views/Purchases.vue | tail -n 100"
            channel.exec_command(cmd)
            output = channel.makefile().read().decode()
            print("Remote file content (lines 1150-1250):")
            print(output)
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_remote_file()
