"""
智能进销存管理系统 - FastAPI 应用入口
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from database import init_db
from api import (
    auth_router,
    products_router,
    categories_router,
    purchases_router,
    recycles_router,
    inventory_router,
    prices_router,
    stores_router,
)

from fastapi.openapi.docs import (
    get_redoc_html,
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)

settings = get_settings()

# 创建 FastAPI 应用
app = FastAPI(
    title=settings.app_name,
    description="智能进销存管理系统 API, 支持商品管理、进货回收、库存统计、AI 价格预测等功能",
    version="1.0.0",
    docs_url=None, # 禁用默认的 docs
    redoc_url=None
)

@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css",
    )

@app.get("/redoc", include_in_schema=False)
async def redoc_html():
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=app.title + " - ReDoc",
        redoc_js_url="https://unpkg.com/redoc@next/bundles/redoc.standalone.js",
    )

from fastapi import Request, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse
import traceback
import os

import logging
logger = logging.getLogger(__name__)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # 如果是 HTTPException，不捕获为 500，透传处理
    if isinstance(exc, StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )
    
    import sys
    error_type = exc.__class__.__name__
    error_detail = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    error_msg = f"[{error_type}] GLOBAL EXCEPTION CAUGHT: {request.method} {request.url}\n{error_detail}\n"
    
    # 输出到文件
    try:
        with open("error_debug.log", "a", encoding="utf-8") as f:
            f.write(error_msg + "\n" + "="*50 + "\n")
    except:
        pass
        
    # 尝试使用日志记录
    try:
        logger.error(error_msg)
    except:
        pass
        
    return JSONResponse(
        status_code=500,
        content={
            "message": "Internal Server Error", 
            "error_type": error_type, 
            "detail": str(exc),
            "traceback": error_detail if settings.debug else None
        },
    )

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router)
app.include_router(products_router)
app.include_router(categories_router)
app.include_router(purchases_router)
app.include_router(recycles_router)
app.include_router(inventory_router)
app.include_router(prices_router)
app.include_router(stores_router)


@app.on_event("startup")
async def startup_event():
    """应用启动时初始化数据库"""
    init_db()


@app.get("/", tags=["健康检查"])
def root():
    """API 根路径，用于健康检查"""
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health", tags=["健康检查"])
def health_check():
    """健康检查接口"""
    return {"status": "healthy"}
