"""朋友圈数据服务 - 完整解析 sns.db"""
import sqlite3
import re
import json
from pathlib import Path
from typing import Optional
from datetime import datetime

from app.core.config import settings


class SnsService:
    def __init__(self):
        self.sns_db = settings.decrypted_db_path / "sns" / "sns.db"
        self.contact_db = settings.contact_db
        self._contact_cache = None

    def _get_contact_map(self) -> dict:
        if self._contact_cache is not None:
            return self._contact_cache
        if not self.contact_db.exists():
            self._contact_cache = {}
            return self._contact_cache
        conn = sqlite3.connect(str(self.contact_db))
        conn.row_factory = sqlite3.Row
        rows = conn.cursor().execute(
            "SELECT username, nick_name, remark, big_head_url FROM contact"
        ).fetchall()
        conn.close()
        self._contact_cache = {
            r["username"]: {
                "nick_name": r["remark"] or r["nick_name"] or r["username"],
                "avatar": r["big_head_url"] or "",
            }
            for r in rows
        }
        return self._contact_cache

    # ─── XML 解析工具 ──────────────────────────────────

    @staticmethod
    def _xml_cdata(tag: str, xml: str) -> Optional[str]:
        m = re.search(rf'<{tag}><!\[CDATA\[([\s\S]*?)\]\]></{tag}>', xml)
        if m:
            return m.group(1).strip()
        m = re.search(rf'<{tag}>([^<]*)</{tag}>', xml)
        return m.group(1).strip() if m else None

    @staticmethod
    def _xml_attr(tag: str, attr: str, xml: str) -> Optional[str]:
        m = re.search(rf'<{tag}[^>]*{attr}="([^"]*)"', xml)
        return m.group(1) if m else None

    def _parse_post(self, content_xml: str) -> dict:
        """解析单条朋友圈 XML"""
        result = {
            "text": "",
            "images": [],
            "videos": [],
            "location": None,
            "latitude": None,
            "longitude": None,
        }

        # 文字内容
        result["text"] = self._xml_cdata("contentDesc", content_xml) or ""

        # 位置
        loc_match = re.search(
            r'<location\s+latitude="([^"]*)"\s+longitude="([^"]*)"[^>]*poiName="([^"]*)"',
            content_xml
        )
        if not loc_match:
            loc_match = re.search(
                r'<location[^>]*poiName="([^"]*)"[^>]*latitude="([^"]*)"[^>]*longitude="([^"]*)"',
                content_xml
            )
            if loc_match:
                result["location"] = loc_match.group(1) or None
                result["latitude"] = float(loc_match.group(2)) if loc_match.group(2) != "0" else None
                result["longitude"] = float(loc_match.group(3)) if loc_match.group(3) != "0" else None
        else:
            result["latitude"] = float(loc_match.group(1)) if loc_match.group(1) != "0" else None
            result["longitude"] = float(loc_match.group(2)) if loc_match.group(2) != "0" else None
            result["location"] = loc_match.group(3) or None

        # 图片/视频 — 匹配 <media> 块
        media_blocks = re.findall(r'<media>([\s\S]*?)</media>', content_xml)
        for block in media_blocks:
            media_type = self._xml_cdata("type", block) or "2"
            # URL: <url type="1" ...>http://...</url>
            url_match = re.search(r'<url[^>]*>(https?://[^<]+)</url>', block)
            thumb_match = re.search(r'<thumb[^>]*>(https?://[^<]+)</thumb>', block)
            size_match = re.search(r'<size\s+width="(\d+)"\s+height="(\d+)"', block)

            url = url_match.group(1) if url_match else None
            thumb = thumb_match.group(1) if thumb_match else None

            if media_type == "6":  # 视频
                result["videos"].append({
                    "url": url,
                    "thumb": thumb,
                })
            else:  # 图片
                w = int(size_match.group(1)) if size_match else 0
                h = int(size_match.group(2)) if size_match else 0
                result["images"].append({
                    "url": url,
                    "thumb": thumb,
                    "width": w,
                    "height": h,
                })

        return result

    # ─── 获取朋友圈列表 ────────────────────────────────

    def get_moments(
        self, limit: int = 50, offset: int = 0,
        username: Optional[str] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
    ) -> list[dict]:
        if not self.sns_db.exists():
            return []

        conn = sqlite3.connect(str(self.sns_db))
        conn.row_factory = sqlite3.Row

        # 构建查询
        where_parts = []
        params = []
        if username:
            where_parts.append("user_name = ?")
            params.append(username)
        if start_time:
            where_parts.append(
                "CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12, "
                "INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER) >= ?"
            )
            params.append(start_time)
        if end_time:
            where_parts.append(
                "CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12, "
                "INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER) <= ?"
            )
            params.append(end_time)

        where_clause = " AND ".join(where_parts) if where_parts else "1=1"
        sql = f"""
            SELECT tid, user_name, content
            FROM SnsTimeLine
            WHERE {where_clause}
            ORDER BY tid DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        rows = conn.execute(sql, params).fetchall()

        # 获取所有相关的 feed_id 用于查点赞/评论
        tids = [r["tid"] for r in rows]

        # 批量查询点赞和评论
        likes_map = {}  # feed_id -> [usernames]
        comments_map = {}  # feed_id -> [{from, nick, content, time}]

        if tids:
            placeholders = ",".join(["?"] * len(tids))

            # type=1 是点赞, type=2 是评论
            msg_rows = conn.execute(f"""
                SELECT feed_id, type, from_username, from_nickname, content, create_time
                FROM SnsMessage_tmp3
                WHERE feed_id IN ({placeholders}) AND del_status = 0
                ORDER BY create_time ASC
            """, tids).fetchall()

            for mr in msg_rows:
                fid = mr["feed_id"]
                if mr["type"] == 1:  # 点赞
                    likes_map.setdefault(fid, []).append({
                        "username": mr["from_username"],
                        "nickname": mr["from_nickname"],
                    })
                elif mr["type"] == 2:  # 评论
                    comments_map.setdefault(fid, []).append({
                        "username": mr["from_username"],
                        "nickname": mr["from_nickname"],
                        "content": mr["content"] or "",
                        "create_time": mr["create_time"],
                    })

        conn.close()

        # 组装结果
        contact_map = self._get_contact_map()
        results = []

        for r in rows:
            content_xml = r["content"] or ""
            parsed = self._parse_post(content_xml)

            # 提取 createTime
            ct_match = re.search(r"<createTime>(\d+)</createTime>", content_xml)
            create_time = int(ct_match.group(1)) if ct_match else 0

            uname = r["user_name"]
            cinfo = contact_map.get(uname, {})

            # 点赞者昵称映射
            post_likes = likes_map.get(r["tid"], [])
            for lk in post_likes:
                ci = contact_map.get(lk["username"], {})
                lk["display_name"] = ci.get("nick_name", lk["nickname"] or lk["username"])

            # 评论者昵称映射
            post_comments = comments_map.get(r["tid"], [])
            for cm in post_comments:
                ci = contact_map.get(cm["username"], {})
                cm["display_name"] = ci.get("nick_name", cm["nickname"] or cm["username"])

            results.append({
                "tid": r["tid"],
                "user_name": uname,
                "nick_name": cinfo.get("nick_name", uname),
                "avatar": cinfo.get("avatar", ""),
                "create_time": create_time,
                "text": parsed["text"],
                "images": parsed["images"],
                "videos": parsed["videos"],
                "location": parsed["location"],
                "likes": post_likes,
                "comments": post_comments,
            })

        return results

    # ─── 获取朋友圈用户列表 ────────────────────────────

    def get_moment_users(self) -> list[dict]:
        """获取发过朋友圈的用户列表（按发帖数排序）"""
        if not self.sns_db.exists():
            return []

        conn = sqlite3.connect(str(self.sns_db))
        rows = conn.execute("""
            SELECT user_name, COUNT(*) as post_count,
                   MIN(CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12,
                       INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER)) as first_post,
                   MAX(CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12,
                       INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER)) as last_post
            FROM SnsTimeLine
            GROUP BY user_name
            ORDER BY post_count DESC
        """).fetchall()
        conn.close()

        contact_map = self._get_contact_map()
        result = []
        for r in rows:
            uname = r[0]
            cinfo = contact_map.get(uname, {})
            result.append({
                "username": uname,
                "nick_name": cinfo.get("nick_name", uname),
                "avatar": cinfo.get("avatar", ""),
                "post_count": r[1],
                "first_post": r[2],
                "last_post": r[3],
            })
        return result

    # ─── 朋友圈汇总统计 ────────────────────────────────

    def get_moments_summary(
        self, username: Optional[str] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
    ) -> dict:
        """生成朋友圈汇总统计"""
        moments = self.get_moments(
            limit=10000, username=username,
            start_time=start_time, end_time=end_time,
        )

        total_posts = len(moments)
        total_images = sum(len(m["images"]) for m in moments)
        total_videos = sum(len(m["videos"]) for m in moments)
        total_likes = sum(len(m["likes"]) for m in moments)
        total_comments = sum(len(m["comments"]) for m in moments)

        # 按用户统计
        user_stats = {}
        for m in moments:
            u = m["user_name"]
            if u not in user_stats:
                user_stats[u] = {"nick_name": m["nick_name"], "posts": 0, "likes_received": 0, "comments_received": 0}
            user_stats[u]["posts"] += 1
            user_stats[u]["likes_received"] += len(m["likes"])
            user_stats[u]["comments_received"] += len(m["comments"])

        # 时间范围
        times = [m["create_time"] for m in moments if m["create_time"]]
        time_range = {
            "earliest": min(times) if times else None,
            "latest": max(times) if times else None,
        }

        # 热门帖子（点赞+评论最多）
        top_posts = sorted(moments, key=lambda m: len(m["likes"]) + len(m["comments"]), reverse=True)[:10]

        return {
            "total_posts": total_posts,
            "total_images": total_images,
            "total_videos": total_videos,
            "total_likes": total_likes,
            "total_comments": total_comments,
            "unique_users": len(user_stats),
            "time_range": time_range,
            "user_stats": sorted(user_stats.values(), key=lambda x: x["posts"], reverse=True)[:20],
            "top_posts": [
                {
                    "nick_name": p["nick_name"],
                    "text": p["text"][:100],
                    "create_time": p["create_time"],
                    "likes": len(p["likes"]),
                    "comments": len(p["comments"]),
                    "images": len(p["images"]),
                }
                for p in top_posts
            ],
        }

    # ─── 导出朋友圈为 HTML ─────────────────────────────

    def export_moments_html(
        self, username: Optional[str] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: int = 500,
    ) -> str:
        """导出朋友圈为独立 HTML 文件"""
        moments = self.get_moments(
            limit=limit, username=username,
            start_time=start_time, end_time=end_time,
        )
        summary = self.get_moments_summary(
            username=username, start_time=start_time, end_time=end_time,
        )

        def fmt_time(ts):
            if not ts:
                return ""
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")

        def esc(s):
            return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

        # 构建 HTML
        posts_html = []
        for m in moments:
            imgs_html = ""
            if m["images"]:
                imgs = "".join(
                    f'<div class="img-wrap"><img src="{esc(img["url"] or img.get("thumb",""))}" '
                    f'loading="lazy" onerror="this.parentElement.style.display=\'none\'"/></div>'
                    for img in m["images"][:9]
                )
                cols = 1 if len(m["images"]) == 1 else (2 if len(m["images"]) <= 4 else 3)
                imgs_html = f'<div class="img-grid" style="grid-template-columns:repeat({cols},1fr)">{imgs}</div>'

            likes_html = ""
            if m["likes"]:
                names = ", ".join(esc(lk["display_name"]) for lk in m["likes"][:20])
                likes_html = f'<div class="likes">❤️ {names}</div>'

            comments_html = ""
            if m["comments"]:
                cs = "".join(
                    f'<div class="comment"><b>{esc(cm["display_name"])}</b>: {esc(cm["content"])}</div>'
                    for cm in m["comments"]
                )
                comments_html = f'<div class="comments">{cs}</div>'

            loc_html = f'<div class="location">📍 {esc(m["location"])}</div>' if m["location"] else ""

            posts_html.append(f'''
            <div class="post">
                <div class="post-header">
                    <div class="avatar">{esc(m["nick_name"][0])}</div>
                    <div>
                        <div class="nickname">{esc(m["nick_name"])}</div>
                        <div class="time">{fmt_time(m["create_time"])}</div>
                    </div>
                </div>
                <div class="text">{esc(m["text"]).replace(chr(10), "<br>")}</div>
                {imgs_html}
                {loc_html}
                {likes_html}
                {comments_html}
            </div>''')

        # 用户统计表
        user_rows = "".join(
            f'<tr><td>{esc(u["nick_name"])}</td><td>{u["posts"]}</td>'
            f'<td>{u["likes_received"]}</td><td>{u["comments_received"]}</td></tr>'
            for u in summary["user_stats"]
        )

        tr = summary["time_range"]
        html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>朋友圈汇总报告</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif; background: #f5f5f5; color: #333; padding: 20px; max-width: 800px; margin: 0 auto; }}
h1 {{ text-align: center; margin: 20px 0; color: #07c160; }}
.summary {{ background: white; border-radius: 12px; padding: 24px; margin-bottom: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
.stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 16px; margin: 16px 0; }}
.stat {{ text-align: center; }}
.stat .num {{ font-size: 28px; font-weight: bold; color: #07c160; }}
.stat .label {{ font-size: 12px; color: #999; margin-top: 4px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid #eee; }}
th {{ background: #f9f9f9; font-size: 13px; color: #666; }}
.post {{ background: white; border-radius: 12px; padding: 16px; margin-bottom: 12px; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }}
.post-header {{ display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }}
.avatar {{ width: 40px; height: 40px; border-radius: 8px; background: linear-gradient(135deg, #07c160, #06ad56); color: white; display: flex; align-items: center; justify-content: center; font-weight: bold; }}
.nickname {{ font-weight: 600; font-size: 14px; }}
.time {{ font-size: 11px; color: #999; }}
.text {{ font-size: 14px; line-height: 1.6; margin-bottom: 10px; white-space: pre-wrap; }}
.img-grid {{ display: grid; gap: 4px; margin-bottom: 10px; }}
.img-wrap {{ aspect-ratio: 1; overflow: hidden; border-radius: 6px; }}
.img-wrap img {{ width: 100%; height: 100%; object-fit: cover; }}
.location {{ font-size: 12px; color: #07c160; margin-bottom: 8px; }}
.likes {{ font-size: 12px; color: #e74c3c; background: #fef2f2; padding: 6px 10px; border-radius: 6px; margin-bottom: 6px; }}
.comments {{ border-top: 1px solid #f0f0f0; padding-top: 8px; }}
.comment {{ font-size: 13px; padding: 4px 0; }}
.comment b {{ color: #576b95; }}
.footer {{ text-align: center; color: #999; font-size: 12px; margin: 24px 0; }}
@media print {{ body {{ padding: 0; }} .post {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<h1>📱 朋友圈汇总报告</h1>
<div class="summary">
    <div class="stats">
        <div class="stat"><div class="num">{summary["total_posts"]}</div><div class="label">总动态</div></div>
        <div class="stat"><div class="num">{summary["total_images"]}</div><div class="label">图片</div></div>
        <div class="stat"><div class="num">{summary["total_videos"]}</div><div class="label">视频</div></div>
        <div class="stat"><div class="num">{summary["total_likes"]}</div><div class="label">点赞</div></div>
        <div class="stat"><div class="num">{summary["total_comments"]}</div><div class="label">评论</div></div>
        <div class="stat"><div class="num">{summary["unique_users"]}</div><div class="label">参与人数</div></div>
    </div>
    <p style="font-size:12px;color:#999;text-align:center">
        时间范围: {fmt_time(tr["earliest"])} ~ {fmt_time(tr["latest"])}
    </p>
    <h3 style="margin-top:16px;font-size:14px;color:#666">用户统计</h3>
    <table>
        <tr><th>用户</th><th>发帖数</th><th>获赞</th><th>获评论</th></tr>
        {user_rows}
    </table>
</div>
{"".join(posts_html)}
<div class="footer">Generated by WeChat Archive Viewer · {datetime.now().strftime("%Y-%m-%d %H:%M")}</div>
</body>
</html>'''
        return html


sns_service = SnsService()
