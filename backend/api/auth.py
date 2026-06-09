"""
认证相关 API 路由
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import List

from database import get_db
from schemas.user import UserCreate, UserLogin, Token, UserResponse, UserUpdate
from services.auth import AuthService

router = APIRouter(prefix="/api/auth", tags=["认证"])
security = HTTPBearer()


from models.user import User

def get_current_user(
    db: Session = Depends(get_db),
    auth: HTTPAuthorizationCredentials = Depends(security)
):
    """从 Token 获取当前登录用户"""
    token = auth.credentials
    user = AuthService.get_current_user(db, token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭据",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.status != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用"
        )
    return user


@router.post("/register", response_model=UserResponse, summary="用户注册")
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """
    用户注册
    
    - **username**: 用户名（3-50字符）
    - **password**: 密码（6-100字符）
    """
    user = AuthService.register(db, user_data)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )
    return user


@router.post("/login", response_model=Token, summary="用户登录")
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """
    用户登录
    
    返回 JWT Token，有效期 7 天
    """
    user = db.query(User).filter(User.username == user_data.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    if user.status != 1:
        raise HTTPException(status_code=403, detail="该账号已被禁用，请联系管理员")
        
    result = AuthService.login(db, user_data)
    if not result:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
        
    return result


@router.get("/me", response_model=UserResponse, summary="获取当前用户信息")
def get_me(current_user = Depends(get_current_user)):
    """获取当前登录用户信息"""
    return current_user

@router.get("/users", response_model=List[UserResponse], summary="获取所有用户列表")
def get_all_users(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取所有用户信息（仅限超级管理员）"""
    if current_user.role != "super_admin":
        raise HTTPException(status_code=403, detail="只有超级管理员可以查看用户列表")
    return db.query(User).all()

@router.put("/users/{user_id}", response_model=UserResponse, summary="修改用户信息")
def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    修改用户信息
    
    只有超级管理员可以修改其他用户信息
    """
    if current_user.role != "super_admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="无权修改该用户信息")
    
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 如果不是超级管理员，禁止修改角色和状态
    update_data = user_data.model_dump(exclude_unset=True)
    if current_user.role != "super_admin":
        update_data.pop('role', None)
        update_data.pop('status', None)
    
    if 'password' in update_data:
        from passlib.context import CryptContext
        pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")
        db_user.password_hash = pwd_context.hash(update_data.pop('password'))
    
    for key, value in update_data.items():
        setattr(db_user, key, value)
    
    db.commit()
    db.refresh(db_user)
    return db_user
