import paramiko

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect('38.76.202.50', username='root', password='wqCmLQKoVr70')

stdin, stdout, stderr = client.exec_command('grep -n "limit_qty" /root/yc_project/backend/services/inventory.py')
print("--- GREP limit_qty in inventory.py ---")
print(stdout.read().decode())

stdin, stdout, stderr = client.exec_command('grep -n "order_quantity" /root/yc_project/backend/api/purchases.py | grep 1173')
print("--- GREP order_quantity in purchases.py ---")
print(stdout.read().decode())

client.close()
