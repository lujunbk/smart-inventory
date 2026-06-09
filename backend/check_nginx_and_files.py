import paramiko

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect('38.76.202.50', username='root', password='wqCmLQKoVr70')

stdin, stdout, stderr = client.exec_command('cat /etc/nginx/sites-enabled/default')
print("--- NGINX CONFIG ---")
print(stdout.read().decode())

stdin, stdout, stderr = client.exec_command('ls -ld /root/yc_project/frontend_dist /var/www/yc_project')
print("--- DIRECTORIES ---")
print(stdout.read().decode())

stdin, stdout, stderr = client.exec_command('ls -l /root/yc_project/frontend_dist/index.html /var/www/yc_project/index.html')
print("--- INDEX.HTML ---")
print(stdout.read().decode())

client.close()
