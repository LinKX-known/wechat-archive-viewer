"""AI 对话服务 - DeepSeek API + RAG"""
import httpx
from typing import Optional

from app.core.config import settings
from app.services.db_service import db_service


SYSTEM_PROMPT = """你是一个微信聊天记录助手。你可以帮用户搜索、回顾和分析他们的微信聊天记录。

当用户提问时：
1. 如果提供了相关聊天记录上下文，基于这些真实记录回答
2. 引用具体的聊天内容时，注明时间和对话人
3. 如果没有找到相关记录，如实告知
4. 保持友好、简洁的回答风格

注意：你只能访问用户提供的聊天记录数据，不要编造不存在的对话内容。"""


class AIService:
    """DeepSeek API 对话服务"""

    def __init__(self):
        self.api_key = settings.DEEPSEEK_API_KEY
        self.base_url = settings.DEEPSEEK_BASE_URL
        self.model = settings.DEEPSEEK_MODEL

    async def chat(
        self,
        user_message: str,
        context_username: Optional[str] = None,
        history: list[dict] = None,
    ) -> dict:
        """发送对话请求到 DeepSeek"""
        # 构建上下文
        context_parts = []
        sources = []

        # 1. 搜索相关聊天记录作为 RAG 上下文
        search_results = db_service.search_messages(
            query=user_message,
            username=context_username,
            limit=10,
        )
        if search_results:
            context_parts.append("=== 相关聊天记录 ===")
            for i, r in enumerate(search_results[:5], 1):
                from datetime import datetime
                ts = datetime.fromtimestamp(r["timestamp"]).strftime("%Y-%m-%d %H:%M")
                context_parts.append(f"[{i}] {ts} | {r['content'][:200]}")
                sources.append({
                    "content": r["content"][:200],
                    "timestamp": r["timestamp"],
                    "table": r["table"],
                })
            context_parts.append("")

        # 2. 组装消息
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        if context_parts:
            messages.append({
                "role": "system",
                "content": "\n".join(context_parts),
            })

        # 历史对话
        if history:
            for h in history[-10:]:  # 最多保留10轮
                messages.append(h)

        messages.append({"role": "user", "content": user_message})

        # 3. 调用 API
        if not self.api_key or self.api_key == "your-api-key-here":
            return {
                "reply": "⚠️ DeepSeek API Key 未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。",
                "sources": sources,
            }

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    f"{self.base_url}/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": 0.7,
                        "max_tokens": 2000,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                reply = data["choices"][0]["message"]["content"]
        except Exception as e:
            reply = f"❌ API 调用失败: {str(e)}"

        return {"reply": reply, "sources": sources}


ai_service = AIService()
