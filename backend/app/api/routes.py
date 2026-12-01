"""API 路由"""
from fastapi import APIRouter, Query
from typing import Optional

from app.models.schemas import (
    SessionInfo, MessageItem, SearchRequest, ChatRequest, ChatResponse,
)
from app.services.db_service import db_service
from app.services.ai_service import ai_service
from app.services.sns_service import sns_service
from app.services.image_proxy import fetch_image, get_cache_stats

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
    limit: int = Query(50, ge=1, le=500),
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
    url: str = Query(..., description="图片URL"),
    width: int = Query(0, description="图片宽度"),
    height: int = Query(0, description="图片高度"),
    size: int = Query(0, description="CDN原始大小"),
):
    """代理获取微信CDN图片（优先本地解密缓存，按宽高匹配）"""
    from fastapi.responses import Response
    data = fetch_image(url, width=width, height=height, cdn_size=size)
    if data is None:
        return Response(status_code=404, content=b"Image not available")
    ct = "image/jpeg"
    if data[:4] == b'\x89PNG':
        ct = "image/png"
    elif data[:4] == b'GIF8':
        ct = "image/gif"
    elif data[:4] == b'RIFF':
        ct = "image/webp"
    return Response(content=data, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/image-cache/stats")
async def image_cache_stats():
    """图片缓存统计"""
    return get_cache_stats()
