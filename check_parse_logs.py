import paramiko
import socket
import time

def check_parse_output():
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
            # 获取最近 100 行 journalctl 日志
            channel = transport.open_session()
            channel.exec_command("journalctl -u yc-backend -n 100 --no-pager 2>/dev/null | grep -E 'parse_order_html|parse-order-html|_process_html'")
            out = channel.makefile().read().decode()
            if out.strip():
                print("=== Parse debug logs ===")
                print(out)
            else:
                print("No parse logs in journalctl. Trying stdout log file...")
                channel = transport.open_session()
                channel.exec_command("journalctl -u yc-backend --since '5 minutes ago' --no-pager 2>/dev/null | tail -30")
                out = channel.makefile().read().decode()
                print(out)
            
            transport.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_parse_output()
