import paramiko
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect('38.76.202.50', username='root', password='wqCmLQKoVr70', timeout=20, banner_timeout=60)
stdin, stdout, stderr = client.exec_command('grep index- /var/www/yc_project/index.html')
print(stdout.read().decode())
client.close()
