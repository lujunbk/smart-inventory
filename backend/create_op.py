from database import SessionLocal
from models.user import User, UserRole
from services.auth import AuthService

db = SessionLocal()
auth = AuthService()

# Check if 'operator' exists
op = db.query(User).filter(User.username == 'operator').first()
if not op:
    op = User(
        username='operator',
        password_hash=AuthService.hash_password('operator_pass'),
        role=UserRole.OPERATOR,
        status=1
    )
    db.add(op)
    db.commit()
    print("Created operator")
else:
    print("Operator exists")
db.close()
