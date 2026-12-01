"""API 路由"""
from fastapi import APIRouter, Query
from typing import Optional

from app.models.schemas import (
    SessionInfo, MessageItem, SearchRequest, ChatRequest, ChatResponse,
)
from app.services.db_service import db_service
from app.services.ai_service import ai_service
from app.services.sns_service import sns_service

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
async def get_moments(limit: int = Query(50, ge=1, le=200)):
    """获取朋友圈时间线"""
    return sns_service.get_moments(limit=limit)
