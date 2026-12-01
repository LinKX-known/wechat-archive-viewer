"""API 路由"""
import json
from fastapi import APIRouter, Query
from typing import Optional

from app.models.schemas import (
    SessionInfo, MessageItem, SearchRequest, ChatRequest, ChatResponse,
)
from app.services.db_service import db_service
from app.services.ai_service import ai_service
from app.services.sns_service import sns_service
from app.services.image_proxy import fetch_image, get_cache_stats, get_media_by_id, get_all_media
from app.services.sync_service import sync_service

router = APIRouter()


# ─── 会话 ──────────────────────────────────────────────

@router.get("/sessions", response_model=list[SessionInfo])
async def get_sessions(limit: int = Query(100, ge=1, le=500)):
    """获取最近会话列表"""
    return db_service.get_sessions(limit=limit)


# ─── 联系人 ────────────────────────────────────────────

@router.get("/contacts/search")
async def search_contacts(q: str = "", limit: int = 20):
    """搜索联系人"""
    if not q:
        return []
    return db_service.search_contacts(q, limit=limit)


# ─── 消息 ──────────────────────────────────────────────

@router.get("/messages/{username}", response_model=list[MessageItem])
async def get_messages(
    username: str,
    limit: int = Query(50, ge=1, le=200),
    before_id: Optional[int] = None,
):
    """获取与某联系人的聊天记录"""
    return db_service.get_messages(username, limit=limit, before_id=before_id)


# ─── 搜索 ──────────────────────────────────────────────

@router.post("/search")
async def search_messages(req: SearchRequest):
    """搜索聊天记录"""
    return db_service.search_messages(
        query=req.query,
        username=req.username,
        limit=req.limit,
        offset=req.offset,
    )


# ─── AI 对话 ───────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """AI 对话（基于聊天记录的 RAG）"""
    result = await ai_service.chat(
        user_message=req.message,
        context_username=req.context_username,
        history=req.history,
    )
    return ChatResponse(**result)


# ─── 朋友圈 ──────────────────────────────────────────

@router.get("/moments")
async def get_moments(
    limit: int = Query(50, ge=1, le=20000),
    offset: int = Query(0, ge=0),
    username: Optional[str] = None,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
):
    """获取朋友圈时间线（含点赞、评论、图片）"""
    return sns_service.get_moments(
        limit=limit, offset=offset,
        username=username, start_time=start_time, end_time=end_time,
    )


@router.get("/moments/users")
async def get_moment_users():
    """获取发过朋友圈的用户列表"""
    return sns_service.get_moment_users()


@router.get("/moments/months")
async def get_moments_months(username: Optional[str] = None):
    """按月统计朋友圈数量（用于月份导航）"""
    return sns_service.get_moments_months(username=username)


@router.get("/moments/missing")
async def get_moments_missing(username: Optional[str] = None):
    """微信已清理、快照也未覆盖的帖子清单（指导重新拉取）"""
    return sns_service.get_missing_posts(username=username)


@router.get("/moments/count")
async def get_moments_count(
    username: Optional[str] = None,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
):
    """符合筛选条件的总条数（前端显示 已加载X/共Y）"""
    return {
        "total": sns_service.get_moments_count(
            username=username, start_time=start_time, end_time=end_time
        )
    }


@router.get("/moments/summary")
async def get_moments_summary(
    username: Optional[str] = None,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
):
    """朋友圈汇总统计"""
    return sns_service.get_moments_summary(
        username=username, start_time=start_time, end_time=end_time,
    )


@router.get("/moments/export")
async def export_moments(
    username: Optional[str] = None,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
    limit: int = Query(500, ge=1, le=2000),
):
    """导出朋友圈为 HTML"""
    from fastapi.responses import HTMLResponse
    html = sns_service.export_moments_html(
        username=username, start_time=start_time, end_time=end_time, limit=limit,
    )
    return HTMLResponse(content=html)


# ─── 图片代理 ────────────────────────────────────────

@router.get("/image-proxy")
async def image_proxy(
    url: str = Query("", description="图片CDN URL"),
    local_id: str = Query("", description="本地媒体ID"),
    token: str = Query("", description="CDN认证token"),
    key: str = Query("", description="ISAAC-64解密密钥(字符串)"),
    is_video: bool = Query(False, description="是否为视频"),
    width: int = Query(0),
    height: int = Query(0),
    size: int = Query(0),
):
    """获取图片/视频：本地缓存 → CDN下载+ISAAC-64解密"""
    from fastapi.responses import Response
    key_int = int(key) if key else 0
    data = fetch_image(url=url, local_id=local_id, token=token, key=key_int, is_video=is_video)
    if data is None:
        return Response(status_code=404, content=b"Media not available")
    ct = "image/jpeg"
    if data[:4] == b'\x89PNG':
        ct = "image/png"
    elif data[:4] == b'GIF8':
        ct = "image/gif"
    elif data[:4] == b'RIFF':
        ct = "image/webp"
    elif len(data) > 8 and data[4:8] == b'ftyp':
        ct = "video/mp4"
    return Response(content=data, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/media/{local_id}")
async def get_media(local_id: str):
    """根据本地ID获取解密后的媒体文件（图片/视频）"""
    from fastapi.responses import Response
    info = get_media_by_id(local_id)
    if not info or not info.get("data"):
        return Response(status_code=404, content=b"Not found")
    data = info["data"]
    if info["type"] == "video":
        ct = "video/mp4"
    elif data[:4] == b'\x89PNG':
        ct = "image/png"
    else:
        ct = "image/jpeg"
    return Response(content=data, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/media")
async def list_media(type: str = Query("image", description="image 或 video")):
    """列出所有本地解密后的媒体文件元数据"""
    return get_all_media(media_type=type)


@router.get("/image-cache/stats")
async def image_cache_stats():
    """媒体缓存统计"""
    return get_cache_stats()


# ─── 同步 ────────────────────────────────────────────

@router.get("/sync/status")
async def sync_status():
    """获取同步状态"""
    return sync_service.get_status()


@router.get("/snapshots")
async def snapshot_stats():
    """朋友圈数据快照状态（防止微信清理导致永久丢失）"""
    from app.services.snapshot_service import get_stats
    return get_stats()


@router.post("/snapshots/take")
async def snapshot_take():
    """立即保存一份当前数据快照"""
    from app.services.snapshot_service import take_snapshot
    p = take_snapshot(force=True)
    return {"saved": bool(p), "file": p.name if p else None}


@router.get("/snapshots/history")
async def snapshot_history(limit: int = Query(200, ge=1, le=2000)):
    """朋友圈总数变化历史（可发现数据减少的时刻）"""
    from app.services.snapshot_service import get_history
    return get_history(limit=limit)


@router.get("/protection/status")
async def protection_status():
    """数据保护机制自检：原始库存档 / 快照 / 计数历史 / 下降告警 / 基线"""
    from app.services.snapshot_service import get_protection_status
    return get_protection_status()


@router.get("/protection/regressions")
async def protection_regressions():
    """历史下降事件记录"""
    from pathlib import Path
    from app.services.snapshot_service import SNAP_DIR
    p = SNAP_DIR / "regression_log.jsonl"
    out = []
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
    return out


@router.post("/protection/archive-raw")
async def protection_archive_raw():
    """立即存档一份微信原始加密库"""
    from app.services.snapshot_service import archive_raw_db
    p = archive_raw_db()
    return {"saved": bool(p), "file": p.name if p else None}


@router.post("/sync/trigger")
async def sync_trigger():
    """手动触发同步"""
    return sync_service.manual_sync()


@router.post("/sync/auto")
async def sync_auto(enable: bool = Query(True, description="true=开启后台自动同步，false=关闭")):
    """开关后台自动同步（恢复数据时开启：微信一写库就自动重新解密并合并）"""
    if enable:
        sync_service.start(auto=True)
        return {"auto": True, "message": "后台监控已开启，微信写入后会自动同步"}
    else:
        sync_service.stop()
        return {"auto": False, "message": "后台监控已关闭"}


@router.get("/sync/stream")
async def sync_stream():
    """SSE 实时同步事件流"""
    import asyncio
    from fastapi.responses import StreamingResponse

    q = sync_service.subscribe_sse()

    async def event_generator():
        try:
            # Send initial status
            yield f"data: {json.dumps({'event': 'connected', 'status': sync_service.status})}\n\n"
            while True:
                try:
                    # Wait for messages with timeout (keepalive)
                    msg = await asyncio.to_thread(q.get, timeout=30)
                    yield msg
                except Exception:
                    # Send keepalive
                    yield ": keepalive\n\n"
        finally:
            sync_service.unsubscribe_sse(q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
