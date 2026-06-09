from database import SessionLocal
from models.user import User, UserRole
from services.auth import AuthService
import sys

def seed_admin():
    db = SessionLocal()
    try:
        # 检查是否已存在管理员
        admin = db.query(User).filter(User.username == 'admin').first()
        if not admin:
            print("Creating default admin user...")
            admin = User(
                username='admin',
                password_hash=AuthService.hash_password('admin123'),
                role=UserRole.SUPER_ADMIN,
                status=1,
                note='Initial super admin'
            )
            db.add(admin)
            db.commit()
            print("Admin user created successfully. Username: admin, Password: admin123")
        else:
            print("Admin user already exists.")
            
        # 检查是否已存在操作员
        operator = db.query(User).filter(User.username == 'operator').first()
        if not operator:
            print("Creating default operator user...")
            operator = User(
                username='operator',
                password_hash=AuthService.hash_password('operator123'),
                role=UserRole.OPERATOR,
                status=1,
                note='Initial operator'
            )
            db.add(operator)
            db.commit()
            print("Operator user created successfully. Username: operator, Password: operator123")
            
    except Exception as e:
        print(f"Error seeding admin: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_admin()
