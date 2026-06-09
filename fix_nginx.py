import paramiko
import socket
import time

def fix_nginx_limit():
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
            print("Authenticated! Modifying Nginx config...")
            sftp = paramiko.SFTPClient.from_transport(transport)
            
            # 1. Back up the default config
            remote_path = "/etc/nginx/sites-enabled/default"
            backup_path = "/etc/nginx/sites-enabled/default.bak"
            
            # Read current content
            with sftp.open(remote_path, 'r') as f:
                content = f.read().decode()
                
            print("Current config read.")
            
            # 2. Inject client_max_body_size into the server block if not present
            if "client_max_body_size" not in content:
                # Add it inside the server { ... } block
                if "server {" in content:
                    new_content = content.replace("server {", "server {\n    client_max_body_size 50M;")
                else:
                    # Fallback: add to the beginning
                    new_content = "client_max_body_size 50M;\n" + content
            else:
                import re
                new_content = re.sub(r'client_max_body_size\s+\d+\w+;', 'client_max_body_size 50M;', content)
            
            # 3. Write back the new config
            with sftp.open(remote_path, 'w') as f:
                f.write(new_content)
                
            print("Config updated. Testing and reloading...")
            sftp.close()
            
            # 4. Reload Nginx
            channel = transport.open_session()
            channel.exec_command("nginx -t && systemctl reload nginx")
            
            stdout = channel.makefile().read().decode()
            stderr = channel.makefile_stderr().read().decode()
            
            print("STDOUT:", stdout)
            print("STDERR:", stderr)
            
            transport.close()
            print("Task completed.")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    fix_nginx_limit()
