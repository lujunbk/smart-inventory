"""
用户模型
定义用户表结构和相关方法
"""

from sqlalchemy import Column, Integer, String, DateTime, Enum
from sqlalchemy.sql import func
from database import Base
import enum


class UserRole(str, enum.Enum):
    """用户角色枚举"""
    SUPER_ADMIN = "super_admin" # 超级管理员 (全局)
    ADMIN = "admin"              # 管理员 (门店级)
    OPERATOR = "operator"        # 操作员
    VIEWER = "viewer"            # 查看者


class User(Base):
    """用户表"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True, comment="用户名")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    role = Column(String(20), default=UserRole.OPERATOR, comment="用户角色")
    status = Column(Integer, default=1, comment="状态：1启用 0禁用")
    note = Column(String(255), nullable=True, comment="备注")
    create_time = Column(DateTime, server_default=func.now(), comment="创建时间")
    
    def __repr__(self):
        return f"<User(id={self.id}, username={self.username}, role={self.role})>"
