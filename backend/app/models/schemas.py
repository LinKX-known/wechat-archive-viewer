"""Pydantic 数据模型"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class SessionInfo(BaseModel):
    username: str
    nick_name: Optional[str] = None
    remark: Optional[str] = None
    summary: Optional[str] = None
    last_timestamp: Optional[int] = None
    unread_count: int = 0
    avatar_url: Optional[str] = None
    is_group: bool = False


class MessageItem(BaseModel):
    local_id: int
    server_id: Optional[int] = None
    msg_type: int
    sender_username: Optional[str] = None
    sender_nick: Optional[str] = None
    content: str
    timestamp: int
    is_self: bool = False
    media_path: Optional[str] = None


class SearchRequest(BaseModel):
    query: str
    username: Optional[str] = None
    start_time: Optional[int] = None
    end_time: Optional[int] = None
    limit: int = 50
    offset: int = 0


class ChatRequest(BaseModel):
    message: str
    context_username: Optional[str] = None
    history: list[dict] = []


class ChatResponse(BaseModel):
    reply: str
    sources: list[dict] = []
