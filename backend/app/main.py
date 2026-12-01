"""FastAPI 主入口"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import settings

app = FastAPI(
    title="WeChat Archive Viewer",
    description="微信聊天记录查看与AI对话工具",
    version="0.1.0",
)

# CORS - 允许前端开发服务器访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 路由
app.include_router(router, prefix="/api")


@app.on_event("startup")
async def startup_preload():
    """启动时预加载朋友圈数据到内存，并启动文件同步监控"""
    from app.services.sns_service import sns_service
    from app.services.sync_service import sync_service

    # 注册同步完成回调：重新加载内存数据
    def on_sync_complete():
        print("[sync] Reloading data after decrypt...")
        # Snapshot the fresh data BEFORE reload, so future WeChat pruning can be undone
        try:
            from app.services.snapshot_service import take_snapshot
            take_snapshot()
        except Exception as e:
            print(f"[sync] snapshot failed: {e}")
        # Reset SNS service to force reload
        sns_service._loaded = False
        sns_service._all_moments = []
        sns_service._all_users = []
        sns_service.preload()
        print("[sync] Data reload triggered")
    sync_service.set_on_sync_complete(on_sync_complete)
    # Manual mode by default for maximum stability (no background decryption churn).
    # User clicks the "同步" button in the UI to refresh data on demand.
    sync_service.start(auto=False)
    sns_service.preload()
    print("[startup] Moments preload started; sync in MANUAL mode")


@app.get("/")
async def root():
    return {
        "name": "WeChat Archive Viewer",
        "version": "0.1.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/api/health")
async def health():
    from pathlib import Path
    db_ok = Path(settings.session_db).exists()
    return {
        "status": "ok" if db_ok else "warning",
        "db_connected": db_ok,
        "wxid": settings.WECHAT_WXID,
        "db_dir": str(settings.decrypted_db_path),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,
    )
