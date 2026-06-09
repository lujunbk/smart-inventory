import paramiko
import time

def final_fix():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect('38.76.202.50', username='root', password='wqCmLQKoVr70', timeout=20)
        print("Connected!")
        
        # 使用 sed 彻底清理所有 local import StoreService 行
        # 匹配 \"    from services.store import StoreService\" 这种缩进的导入并删除
        cmd = "sed -i '/[[:space:]]from services.store import StoreService/d' /root/yc_project/backend/api/products.py"
        ssh.exec_command(cmd)
        
        # 确保头部有导入
        cmd = "grep -q 'from services.store import StoreService' /root/yc_project/backend/api/products.py || sed -i '1i from services.store import StoreService' /root/yc_project/backend/api/products.py"
        ssh.exec_command(cmd)
        
        # 重启
        ssh.exec_command("systemctl restart yc-backend")
        print("Fixed and restarted!")
    except Exception as e:
        print(f"Failed: {e}")
    finally:
        ssh.close()

if __name__ == "__main__":
    final_fix()
