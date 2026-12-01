"""朋友圈数据服务 - 读取 sns.db"""
import sqlite3
import re
from pathlib import Path
from typing import Optional

from app.core.config import settings


class SnsService:
    def __init__(self):
        self.sns_db = settings.decrypted_db_path / "sns" / "sns.db"
        self.contact_db = settings.contact_db

    def _get_contact_map(self) -> dict:
        """获取 username -> nick_name 映射"""
        if not self.contact_db.exists():
            return {}
        conn = sqlite3.connect(str(self.contact_db))
        conn.row_factory = sqlite3.Row
        rows = conn.cursor().execute(
            "SELECT username, nick_name, remark FROM contact"
        ).fetchall()
        conn.close()
        return {r["username"]: r["remark"] or r["nick_name"] or r["username"] for r in rows}

    def get_moments(self, limit: int = 50) -> list[dict]:
        """获取朋友圈时间线"""
        if not self.sns_db.exists():
            return []

        conn = sqlite3.connect(str(self.sns_db))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        rows = cur.execute("""
            SELECT tid, user_name, content
            FROM SnsTimeLine
            ORDER BY tid DESC
            LIMIT ?
        """, (limit,)).fetchall()
        conn.close()

        contact_map = self._get_contact_map()
        results = []

        for r in rows:
            content_xml = r["content"] or ""
            create_time = self._extract_create_time(content_xml)
            nick_name = contact_map.get(r["user_name"], r["user_name"])

            results.append({
                "tid": r["tid"],
                "user_name": r["user_name"],
                "nick_name": nick_name,
                "content": content_xml,
                "create_time": create_time,
            })

        return results

    def _extract_create_time(self, xml: str) -> Optional[int]:
        """从 XML 中提取 createTime"""
        m = re.search(r"<createTime>(\d+)</createTime>", xml)
        return int(m.group(1)) if m else None


sns_service = SnsService()
