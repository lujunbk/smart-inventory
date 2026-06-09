import paramiko
import socket
import sys

def get_logs_robust():
    host = "38.76.202.50"
    user = "root"
    pw = "wqCmLQKoVr70"
    command = "journalctl -u yc-backend | grep -C 30 '/parse-file' | tail -n 100"
    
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
            channel.exec_command(command)
            
            # Read output
            out = b""
            while True:
                if channel.recv_ready():
                    out += channel.recv(4096)
                if channel.exit_status_ready():
                    break
            
            # Get any remaining data
            while channel.recv_ready():
                out += channel.recv(4096)
                
            print("--- LOGS ---")
            print(out.decode('utf-8', errors='replace'))
            
            channel.close()
            transport.close()
        else:
            print("Auth failed.")
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    get_logs_robust()
