"""微信解密数据库读取服务"""
import sqlite3
import hashlib
import zlib
from pathlib import Path
from typing import Optional
import zstandard as zstd

from app.core.config import settings
from app.models.schemas import SessionInfo, MessageItem


class WeChatDBService:
    """读取已解密的微信数据库"""

    def __init__(self):
        self.db_dir = settings.decrypted_db_path
        self.my_wxid = settings.WECHAT_WXID
        self._zstd_dctx = zstd.ZstdDecompressor()

    # ─── 会话列表 ───────────────────────────────────────

    def get_sessions(self, limit: int = 100) -> list[SessionInfo]:
        """获取最近会话列表"""
        # Step 1: 从 session.db 获取会话
        conn = sqlite3.connect(str(settings.session_db))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        rows = cur.execute("""
            SELECT username, summary, last_timestamp, unread_count, type,
                   last_sender_display_name
            FROM SessionTable
            WHERE last_timestamp > 0
            ORDER BY sort_timestamp DESC
            LIMIT ?
        """, (limit,)).fetchall()
        conn.close()

        # Step 2: 批量从 contact.db 获取联系人信息
        usernames = [r["username"] for r in rows]
        contact_map = {}
        if usernames:
            conn2 = sqlite3.connect(str(settings.contact_db))
            conn2.row_factory = sqlite3.Row
            cur2 = conn2.cursor()
            placeholders = ",".join(["?"] * len(usernames))
            contact_rows = cur2.execute(f"""
                SELECT username, nick_name, remark, big_head_url
                FROM contact
                WHERE username IN ({placeholders})
            """, usernames).fetchall()
            contact_map = {r["username"]: dict(r) for r in contact_rows}
            conn2.close()

        # Step 3: 合并结果
        sessions = []
        for r in rows:
            uname = r["username"]
            c = contact_map.get(uname, {})
            display_name = r["last_sender_display_name"] or ""
            sessions.append(SessionInfo(
                username=uname,
                nick_name=c.get("nick_name") or display_name,
                remark=c.get("remark"),
                summary=r["summary"],
                last_timestamp=r["last_timestamp"],
                unread_count=r["unread_count"] or 0,
                avatar_url=c.get("big_head_url"),
                is_group=(r["type"] == 2) if r["type"] else False,
            ))

        return sessions

    # ─── 联系人 ────────────────────────────────────────

    def get_contact(self, username: str) -> Optional[dict]:
        """获取单个联系人信息"""
        conn = sqlite3.connect(str(settings.contact_db))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        row = cur.execute(
            "SELECT * FROM contact WHERE username = ?", (username,)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def search_contacts(self, keyword: str, limit: int = 20) -> list[dict]:
        """搜索联系人"""
        conn = sqlite3.connect(str(settings.contact_db))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        like = f"%{keyword}%"
        rows = cur.execute("""
            SELECT username, nick_name, remark, alias, big_head_url
            FROM contact
            WHERE nick_name LIKE ? OR remark LIKE ? OR alias LIKE ? OR username LIKE ?
            LIMIT ?
        """, (like, like, like, like, limit)).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ─── 消息 ──────────────────────────────────────────

    def _get_msg_table_name(self, username: str) -> str:
        """根据用户名计算消息表名: Msg_MD5(username)"""
        md5 = hashlib.md5(username.encode("utf-8")).hexdigest()
        return f"Msg_{md5}"

    def _find_msg_db(self, table_name: str) -> Optional[Path]:
        """在多个 message_N.db 中找到包含指定表且数据最新的数据库"""
        msg_dir = settings.message_dir
        db_files = sorted(msg_dir.glob("message_*.db"), key=lambda p: p.stem)
        best_db = None
        best_ts = 0
        for db_path in db_files:
            if "fts" in db_path.name:
                continue
            try:
                conn = sqlite3.connect(str(db_path))
                cur = conn.cursor()
                exists = cur.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (table_name,)
                ).fetchone()
                if exists:
                    row = cur.execute(f'SELECT MAX(create_time) FROM "{table_name}"').fetchone()
                    ts = row[0] if row and row[0] else 0
                    if ts > best_ts:
                        best_ts = ts
                        best_db = db_path
                conn.close()
            except Exception:
                continue
        return best_db

    def _decompress_content(self, content: bytes, ct_flag: int) -> str:
        """解压消息内容（zstd 或明文）"""
        if not content:
            return ""
        if isinstance(content, str):
            return content
        if ct_flag == 4:  # zstd compressed
            try:
                return self._zstd_dctx.decompress(content).decode("utf-8", errors="replace")
            except Exception:
                return content.decode("utf-8", errors="replace")
        return content.decode("utf-8", errors="replace")

    def get_messages(
        self, username: str, limit: int = 50, before_id: Optional[int] = None
    ) -> list[MessageItem]:
        """获取与某联系人的聊天记录"""
        table_name = self._get_msg_table_name(username)
        db_path = self._find_msg_db(table_name)
        if not db_path:
            return []

        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # 获取 Name2Id 映射（从当前消息DB）
        name2id = {}
        try:
            rows = cur.execute("SELECT rowid, username FROM Name2Id").fetchall()
            name2id = {r["rowid"]: r["username"] for r in rows}
        except Exception:
            pass

        # 补充：从 contact.db 构建 username -> nick_name 映射
        contact_map = {}
        try:
            c_conn = sqlite3.connect(str(settings.contact_db))
            c_conn.row_factory = sqlite3.Row
            c_rows = c_conn.cursor().execute(
                "SELECT username, nick_name, remark FROM contact"
            ).fetchall()
            contact_map = {
                r["username"]: r["remark"] or r["nick_name"] or r["username"]
                for r in c_rows
            }
            c_conn.close()
        except Exception:
            pass

        where = ""
        params: list = []
        if before_id is not None:
            where = "WHERE local_id < ?"
            params.append(before_id)

        sql = f"""
            SELECT local_id, server_id, local_type, create_time,
                   real_sender_id, message_content, WCDB_CT_message_content
            FROM "{table_name}"
            {where}
            ORDER BY local_id DESC
            LIMIT ?
        """
        params.append(limit)
        rows = cur.execute(sql, params).fetchall()
        conn.close()

        messages = []
        for r in reversed(rows):  # 返回时间正序
            raw_content = r["message_content"]
            ct = r["WCDB_CT_message_content"] or 0
            content = self._decompress_content(raw_content, ct)

            sender_id = r["real_sender_id"]
            sender_username = name2id.get(sender_id, "")
            is_self = (sender_username == self.my_wxid)

            # 从群消息内容中提取发送者（格式: "wxid_xxx:\n实际内容"）
            display_name = None
            if not is_self and not sender_username and content and ":\n" in content:
                parts = content.split(":\n", 1)
                possible_wxid = parts[0].strip()
                if possible_wxid.startswith("wxid_") or "@" in possible_wxid:
                    sender_username = possible_wxid
                    content = parts[1]

            # 获取显示名称
            if sender_username:
                display_name = contact_map.get(sender_username, sender_username)

            msg_type = r["local_type"] & 0xFFFF if r["local_type"] else 0

            messages.append(MessageItem(
                local_id=r["local_id"],
                server_id=r["server_id"],
                msg_type=msg_type,
                sender_username=sender_username,
                sender_nick=display_name,
                content=content,
                timestamp=r["create_time"] or 0,
                is_self=is_self,
            ))

        return messages

    # ─── 全文搜索 ──────────────────────────────────────

    def search_messages(
        self, query: str, username: Optional[str] = None,
        limit: int = 50, offset: int = 0
    ) -> list[dict]:
        """搜索聊天记录（使用 FTS5 或 LIKE 回退）"""
        results = []

        if username:
            # 搜索特定联系人
            results = self._search_in_user(username, query, limit, offset)
        else:
            # 全局搜索：遍历所有 message_N.db
            msg_dir = settings.message_dir
            db_files = sorted(msg_dir.glob("message_*.db"),
                              key=lambda p: p.stem)
            for db_path in db_files:
                if "fts" in db_path.name:
                    continue
                found = self._search_in_db(db_path, query, limit - len(results))
                results.extend(found)
                if len(results) >= limit:
                    break

        return results[:limit]

    def _search_in_user(self, username: str, query: str,
                        limit: int, offset: int) -> list[dict]:
        table_name = self._get_msg_table_name(username)
        db_path = self._find_msg_db(table_name)
        if not db_path:
            return []
        return self._search_in_db(db_path, query, limit, offset, table_name)

    def _search_in_db(self, db_path: Path, query: str,
                      limit: int, offset: int = 0,
                      table_name: Optional[str] = None) -> list[dict]:
        """在单个数据库中搜索"""
        results = []
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # 获取该 DB 中所有 Msg_ 表
        if table_name:
            tables = [(table_name,)]
        else:
            tables = cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Msg_%'"
            ).fetchall()

        like_pattern = f"%{query}%"
        for (tbl,) in tables:
            if len(results) >= limit:
                break
            try:
                rows = cur.execute(f"""
                    SELECT local_id, local_type, create_time,
                           message_content, WCDB_CT_message_content
                    FROM "{tbl}"
                    WHERE CAST(message_content AS TEXT) LIKE ?
                    ORDER BY create_time DESC
                    LIMIT ? OFFSET ?
                """, (like_pattern, limit - len(results), offset)).fetchall()

                for r in rows:
                    raw = r["message_content"]
                    ct = r["WCDB_CT_message_content"] or 0
                    content = self._decompress_content(raw, ct)
                    msg_type = r["local_type"] & 0xFFFF if r["local_type"] else 0
                    results.append({
                        "table": tbl,
                        "local_id": r["local_id"],
                        "msg_type": msg_type,
                        "content": content,
                        "timestamp": r["create_time"] or 0,
                        "db_path": str(db_path),
                    })
            except Exception:
                continue

        conn.close()
        return results


# 单例
db_service = WeChatDBService()
