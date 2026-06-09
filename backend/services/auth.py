"""
认证服务模块
处理用户注册、登录、Token 生成等逻辑
"""

from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import jwt, JWTError

from models.user import User, UserRole
from schemas.user import UserCreate, UserLogin, UserResponse, Token
from config import get_settings

settings = get_settings()

# 密码加密上下文
# on Windows, passlib + bcrypt sometimes has issues with newer bcrypt versions
# switch to pbkdf2_sha256 as default, keeping bcrypt for compatibility
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")


class AuthService:
    """认证服务类"""
    
    @staticmethod
    def hash_password(password: str) -> str:
        """密码哈希"""
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """验证密码"""
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
        """创建 JWT Token"""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(days=settings.access_token_expire_days)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(
            to_encode, 
            settings.secret_key, 
            algorithm=settings.algorithm
        )
        return encoded_jwt
    
    @staticmethod
    def decode_token(token: str) -> Optional[dict]:
        """解码 JWT Token"""
        try:
            payload = jwt.decode(
                token, 
                settings.secret_key, 
                algorithms=[settings.algorithm]
            )
            return payload
        except JWTError:
            return None
    
    @classmethod
    def register(cls, db: Session, user_data: UserCreate) -> Optional[User]:
        """
        用户注册
        返回创建的用户，如果用户名已存在返回 None
        """
        # 检查用户名是否存在
        existing_user = db.query(User).filter(User.username == user_data.username).first()
        if existing_user:
            return None
        
        # 创建新用户
        user = User(
            username=user_data.username,
            password_hash=cls.hash_password(user_data.password),
            role=UserRole.OPERATOR,
            status=1
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    
    @classmethod
    def login(cls, db: Session, user_data: UserLogin) -> Optional[Token]:
        """
        用户登录
        返回 Token 对象，如果验证失败返回 None
        """
        user = db.query(User).filter(User.username == user_data.username).first()
        if not user:
            return None
        
        if not cls.verify_password(user_data.password, user.password_hash):
            return None
        
        if user.status != 1:
            return None
        
        # 生成 Token
        access_token = cls.create_access_token(
            data={"sub": user.username, "user_id": user.id}
        )
        
        return Token(
            access_token=access_token,
            user=UserResponse.model_validate(user)
        )
    
    @classmethod
    def get_current_user(cls, db: Session, token: str) -> Optional[User]:
        """
        从 Token 获取当前用户
        """
        payload = cls.decode_token(token)
        if not payload:
            return None
        
        username = payload.get("sub")
        if not username:
            return None
        
        user = db.query(User).filter(User.username == username).first()
        return user
