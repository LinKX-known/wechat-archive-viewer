"""朋友圈数据服务 - 使用 wechatauto-replica 精确匹配本地缓存"""
import sqlite3
import re
import os
import hashlib
from pathlib import Path
from typing import Optional
from datetime import datetime

from app.core.config import settings


class SnsService:
    def __init__(self):
        self.sns_db = settings.decrypted_db_path / "sns" / "sns.db"
        self.contact_db = settings.contact_db
        self._contact_cache = None
        self._moment_db = None
        self._media_dl = None
        self._wa_initialized = False

    def _init_wechatauto(self):
        """懒加载 wechatauto"""
        if self._wa_initialized:
            return
        try:
            from wechatauto import WeChatDB, MomentDB, MediaDownloader
            db = WeChatDB()
            self._moment_db = MomentDB(db)
            # Load keys
            keys_file = Path(__file__).resolve().parent.parent.parent / "image_keys.json"
            aes_key = None
            if keys_file.exists():
                import json
                data = json.loads(keys_file.read_text())
                aes_key = data.get("aes_key") or data.get("image_key")
            self._media_dl = MediaDownloader(db, image_key=aes_key) if aes_key else MediaDownloader(db)
            # Detect key if not provided
            if not aes_key:
                try:
                    result = self._media_dl.detect_image_key()
                    if isinstance(result, tuple) and len(result) >= 2:
                        import json
                        keys_file.write_text(json.dumps({
                            "aes_key": str(result[0]),
                            "xor_key": int(result[1]),
                        }))
                except Exception:
                    pass
        except Exception as e:
            print(f"[sns_service] wechatauto init failed: {e}")
        self._wa_initialized = True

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

    # ─── XML 解析（兜底，当 wechatauto 不可用时） ──────

    @staticmethod
    def _xml_cdata(tag: str, xml: str) -> Optional[str]:
        m = re.search(rf'<{tag}><!\[CDATA\[([\s\S]*?)\]\]></{tag}>', xml)
        if m:
            return m.group(1).strip()
        m = re.search(rf'<{tag}>([^<]*)</{tag}>', xml)
        return m.group(1).strip() if m else None

    def _parse_post_fallback(self, content_xml: str) -> dict:
        """兜底 XML 解析"""
        result = {"text": "", "images": [], "videos": [], "location": None}
        result["text"] = self._xml_cdata("contentDesc", content_xml) or ""

        loc_match = re.search(
            r'<location[^>]*poiName="([^"]*)"', content_xml
        )
        if loc_match and loc_match.group(1):
            result["location"] = loc_match.group(1)

        for block in re.findall(r'<media>([\s\S]*?)</media>', content_xml):
            media_type = self._xml_cdata("type", block) or "2"
            url_m = re.search(r'<url[^>]*>(https?://[^<]+)</url>', block)
            thumb_m = re.search(r'<thumb[^>]*>(https?://[^<]+)</thumb>', block)
            size_m = re.search(r'<size\s+width="(\d+)"\s+height="(\d+)"(?:\s+totalSize="(\d+)")?', block)
            md5_m = re.search(r'<url[^>]*md5="([^"]*)"', block)

            url = url_m.group(1) if url_m else None
            thumb = thumb_m.group(1) if thumb_m else None
            w = int(size_m.group(1)) if size_m else 0
            h = int(size_m.group(2)) if size_m else 0
            s = int(size_m.group(3)) if size_m and size_m.group(3) else 0
            md5 = md5_m.group(1) if md5_m else ""

            item = {"url": url, "thumb": thumb, "width": w, "height": h, "size": s, "md5": md5, "local_id": ""}

            if media_type == "6":
                result["videos"].append(item)
            else:
                result["images"].append(item)

        return result

    # ─── 使用 wechatauto 获取朋友圈（优先） ──────────

    def _get_moments_via_wechatauto(self, limit: int, offset: int,
                                     username: Optional[str]) -> list[dict]:
        """通过 wechatauto 获取朋友圈，自动匹配本地缓存"""
        self._init_wechatauto()
        if not self._moment_db:
            return []

        try:
            moments = self._moment_db.get_moments(limit=limit + offset)
        except Exception as e:
            print(f"[sns_service] wechatauto get_moments failed: {e}")
            return []

        contact_map = self._get_contact_map()
        results = []

        for m in moments[offset:]:
            uname = m.get("username", "")
            cinfo = contact_map.get(uname, {})

            # Process images - try to find local cache
            images = []
            for img in m.get("images", []):
                md5 = img.get("md5", "")
                url = img.get("url", "")
                size = img.get("size", 0)
                width = img.get("width", 0)
                height = img.get("height", 0)

                local_id = ""
                # Try to find local cached file
                try:
                    local_path = self._moment_db.find_local_media(
                        md5, kind="image", size=size, width=width, height=height
                    )
                    if local_path and self._media_dl:
                        decrypted = self._media_dl.decrypt_image(local_path)
                        if decrypted and len(decrypted) > 100:
                            local_id = hashlib.md5(local_path.encode()).hexdigest()[:16]
                            # Cache the decrypted data
                            from app.services.image_proxy import _media_index
                            _media_index[local_id] = {
                                "path": local_path,
                                "type": "image",
                                "width": width,
                                "height": height,
                                "size": len(decrypted),
                                "data": decrypted,
                            }
                except Exception:
                    pass

                images.append({
                    "url": url,
                    "thumb": img.get("thumb", url),
                    "width": width,
                    "height": height,
                    "size": size,
                    "md5": md5,
                    "local_id": local_id,
                })

            # Process videos
            videos = []
            for vid in m.get("videos", []):
                md5 = vid.get("md5", "")
                url = vid.get("url", "")
                size = vid.get("size", 0)
                width = vid.get("width", 0)
                height = vid.get("height", 0)

                local_id = ""
                try:
                    # Try wechatauto first
                    local_path = self._moment_db.find_local_media(
                        md5, kind="video", size=size
                    ) if self._moment_db else None

                    # Fallback: scan video cache by file size
                    if not local_path and size > 0:
                        from app.services.image_proxy import WX_DATA_DIR
                        for vdir in WX_DATA_DIR.glob("cache/*/Sns/Video"):
                            for vf in vdir.rglob("*"):
                                if vf.is_file() and abs(vf.stat().st_size - size) <= max(512, size * 0.05):
                                    local_path = str(vf)
                                    break
                            if local_path:
                                break

                    if local_path:
                        data = Path(local_path).read_bytes()
                        # Check if V2 encrypted
                        if data[:6] == b"\x07\x08\x56\x32\x08\x07" and self._media_dl:
                            decrypted = self._media_dl.decrypt_image(local_path)
                            if decrypted:
                                data = decrypted
                        local_id = hashlib.md5(local_path.encode()).hexdigest()[:16]
                        from app.services.image_proxy import _media_index
                        _media_index[local_id] = {
                            "path": local_path,
                            "type": "video",
                            "width": width,
                            "height": height,
                            "size": len(data),
                            "data": data,
                        }
                except Exception:
                    pass

                videos.append({
                    "url": url,
                    "thumb": vid.get("thumb", ""),
                    "width": width,
                    "height": height,
                    "size": size,
                    "md5": md5,
                    "local_id": local_id,
                })

            # Likes and comments
            likes = []
            for lk in m.get("likes", []):
                ci = contact_map.get(lk.get("username", ""), {})
                likes.append({
                    "username": lk.get("username", ""),
                    "nickname": lk.get("nickname", ""),
                    "display_name": ci.get("nick_name", lk.get("nickname", lk.get("username", ""))),
                })

            comments = []
            for cm in m.get("comments", []):
                ci = contact_map.get(cm.get("username", ""), {})
                comments.append({
                    "username": cm.get("username", ""),
                    "nickname": cm.get("nickname", ""),
                    "display_name": ci.get("nick_name", cm.get("nickname", cm.get("username", ""))),
                    "content": cm.get("content", ""),
                    "create_time": cm.get("create_time", 0),
                })

            results.append({
                "tid": m.get("tid", 0),
                "user_name": uname,
                "nick_name": cinfo.get("nick_name", m.get("nickname", uname)),
                "avatar": cinfo.get("avatar", ""),
                "create_time": m.get("create_time", 0),
                "text": m.get("text", ""),
                "images": images,
                "videos": videos,
                "location": m.get("location"),
                "likes": likes,
                "comments": comments,
            })

        return results

    # ─── 获取朋友圈列表 ────────────────────────────────

    def get_moments(
        self, limit: int = 50, offset: int = 0,
        username: Optional[str] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
    ) -> list[dict]:
        # 优先使用 wechatauto（精确匹配本地缓存）
        if not start_time and not end_time:
            wa_results = self._get_moments_via_wechatauto(limit, offset, username)
            if wa_results:
                # Filter by username if needed
                if username:
                    wa_results = [r for r in wa_results if r["user_name"] == username]
                return wa_results

        # 兜底：直接读解密后的 sns.db
        if not self.sns_db.exists():
            return []

        conn = sqlite3.connect(str(self.sns_db))
        conn.row_factory = sqlite3.Row

        where_parts = []
        params = []
        if username:
            where_parts.append("user_name = ?")
            params.append(username)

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

        # Get likes/comments
        tids = [r["tid"] for r in rows]
        likes_map = {}
        comments_map = {}
        if tids:
            placeholders = ",".join(["?"] * len(tids))
            msg_rows = conn.execute(f"""
                SELECT feed_id, type, from_username, from_nickname, content, create_time
                FROM SnsMessage_tmp3
                WHERE feed_id IN ({placeholders}) AND del_status = 0
                ORDER BY create_time ASC
            """, tids).fetchall()
            for mr in msg_rows:
                fid = mr["feed_id"]
                if mr["type"] == 1:
                    likes_map.setdefault(fid, []).append({
                        "username": mr["from_username"], "nickname": mr["from_nickname"],
                    })
                elif mr["type"] == 2:
                    comments_map.setdefault(fid, []).append({
                        "username": mr["from_username"], "nickname": mr["from_nickname"],
                        "content": mr["content"] or "", "create_time": mr["create_time"],
                    })
        conn.close()

        contact_map = self._get_contact_map()
        results = []
        for r in rows:
            content_xml = r["content"] or ""
            parsed = self._parse_post_fallback(content_xml)
            ct_match = re.search(r"<createTime>(\d+)</createTime>", content_xml)
            create_time = int(ct_match.group(1)) if ct_match else 0
            uname = r["user_name"]
            cinfo = contact_map.get(uname, {})

            post_likes = likes_map.get(r["tid"], [])
            for lk in post_likes:
                ci = contact_map.get(lk["username"], {})
                lk["display_name"] = ci.get("nick_name", lk["nickname"] or lk["username"])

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

    # ─── 用户列表 ──────────────────────────────────────

    def get_moment_users(self) -> list[dict]:
        if not self.sns_db.exists():
            return []
        conn = sqlite3.connect(str(self.sns_db))
        rows = conn.execute("""
            SELECT user_name, COUNT(*) as post_count,
                   MIN(CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12,
                       INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER)) as first_post,
                   MAX(CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12,
                       INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER)) as last_post
            FROM SnsTimeLine GROUP BY user_name ORDER BY post_count DESC
        """).fetchall()
        conn.close()
        contact_map = self._get_contact_map()
        return [{
            "username": r[0],
            "nick_name": contact_map.get(r[0], {}).get("nick_name", r[0]),
            "avatar": contact_map.get(r[0], {}).get("avatar", ""),
            "post_count": r[1],
            "first_post": r[2],
            "last_post": r[3],
        } for r in rows]

    # ─── 汇总统计 ──────────────────────────────────────

    def get_moments_summary(self, username=None, start_time=None, end_time=None) -> dict:
        moments = self.get_moments(limit=10000, username=username)
        total_posts = len(moments)
        total_images = sum(len(m["images"]) for m in moments)
        total_videos = sum(len(m["videos"]) for m in moments)
        total_likes = sum(len(m["likes"]) for m in moments)
        total_comments = sum(len(m["comments"]) for m in moments)
        local_images = sum(1 for m in moments for img in m["images"] if img.get("local_id"))
        local_videos = sum(1 for m in moments for v in m["videos"] if v.get("local_id"))

        user_stats = {}
        for m in moments:
            u = m["user_name"]
            if u not in user_stats:
                user_stats[u] = {"nick_name": m["nick_name"], "posts": 0, "likes_received": 0, "comments_received": 0}
            user_stats[u]["posts"] += 1
            user_stats[u]["likes_received"] += len(m["likes"])
            user_stats[u]["comments_received"] += len(m["comments"])

        times = [m["create_time"] for m in moments if m["create_time"]]
        top_posts = sorted(moments, key=lambda m: len(m["likes"]) + len(m["comments"]), reverse=True)[:10]

        return {
            "total_posts": total_posts,
            "total_images": total_images,
            "total_videos": total_videos,
            "total_likes": total_likes,
            "total_comments": total_comments,
            "local_images_decrypted": local_images,
            "local_videos_decrypted": local_videos,
            "unique_users": len(user_stats),
            "time_range": {
                "earliest": min(times) if times else None,
                "latest": max(times) if times else None,
            },
            "user_stats": sorted(user_stats.values(), key=lambda x: x["posts"], reverse=True)[:20],
            "top_posts": [{
                "nick_name": p["nick_name"], "text": p["text"][:100],
                "create_time": p["create_time"], "likes": len(p["likes"]),
                "comments": len(p["comments"]), "images": len(p["images"]),
            } for p in top_posts],
        }

    # ─── HTML 导出 ─────────────────────────────────────

    def export_moments_html(self, username=None, start_time=None, end_time=None, limit=500) -> str:
        moments = self.get_moments(limit=limit, username=username)
        summary = self.get_moments_summary(username=username)

        def fmt_time(ts):
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""

        def esc(s):
            return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

        posts_html = []
        for m in moments:
            imgs_html = ""
            if m["images"]:
                imgs = ""
                for img in m["images"][:9]:
                    lid = img.get("local_id", "")
                    src = f"/api/media/{lid}" if lid else (img.get("thumb") or img.get("url") or "")
                    if src:
                        imgs += f'<div class="img-wrap"><img src="{esc(src)}" loading="lazy" onerror="this.parentElement.style.display=\'none\'"/></div>'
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

            loc_html = f'<div class="location">📍 {esc(m["location"])}</div>' if m.get("location") else ""

            posts_html.append(f'''<div class="post">
                <div class="post-header">
                    <div class="avatar">{esc(m["nick_name"][0])}</div>
                    <div><div class="nickname">{esc(m["nick_name"])}</div>
                    <div class="time">{fmt_time(m["create_time"])}</div></div>
                </div>
                <div class="text">{esc(m["text"]).replace(chr(10), "<br>")}</div>
                {imgs_html}{loc_html}{likes_html}{comments_html}
            </div>''')

        user_rows = "".join(
            f'<tr><td>{esc(u["nick_name"])}</td><td>{u["posts"]}</td>'
            f'<td>{u["likes_received"]}</td><td>{u["comments_received"]}</td></tr>'
            for u in summary["user_stats"]
        )

        tr = summary["time_range"]
        return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><title>朋友圈汇总报告</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}body{{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:#f5f5f5;color:#333;padding:20px;max-width:800px;margin:0 auto}}
h1{{text-align:center;margin:20px 0;color:#07c160}}.summary{{background:white;border-radius:12px;padding:24px;margin-bottom:24px;box-shadow:0 2px 8px rgba(0,0,0,.08)}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:16px;margin:16px 0}}.stat{{text-align:center}}.stat .num{{font-size:24px;font-weight:bold;color:#07c160}}.stat .label{{font-size:11px;color:#999;margin-top:4px}}
table{{width:100%;border-collapse:collapse;margin-top:12px}}th,td{{padding:8px 12px;text-align:left;border-bottom:1px solid #eee}}th{{background:#f9f9f9;font-size:13px;color:#666}}
.post{{background:white;border-radius:12px;padding:16px;margin-bottom:12px;box-shadow:0 1px 4px rgba(0,0,0,.06)}}.post-header{{display:flex;align-items:center;gap:10px;margin-bottom:10px}}
.avatar{{width:40px;height:40px;border-radius:8px;background:linear-gradient(135deg,#07c160,#06ad56);color:white;display:flex;align-items:center;justify-content:center;font-weight:bold}}
.nickname{{font-weight:600;font-size:14px}}.time{{font-size:11px;color:#999}}.text{{font-size:14px;line-height:1.6;margin-bottom:10px;white-space:pre-wrap}}
.img-grid{{display:grid;gap:4px;margin-bottom:10px}}.img-wrap{{aspect-ratio:1;overflow:hidden;border-radius:6px}}.img-wrap img{{width:100%;height:100%;object-fit:cover}}
.location{{font-size:12px;color:#07c160;margin-bottom:8px}}.likes{{font-size:12px;color:#e74c3c;background:#fef2f2;padding:6px 10px;border-radius:6px;margin-bottom:6px}}
.comments{{border-top:1px solid #f0f0f0;padding-top:8px}}.comment{{font-size:13px;padding:4px 0}}.comment b{{color:#576b95}}
.footer{{text-align:center;color:#999;font-size:12px;margin:24px 0}}
video{{max-width:100%;border-radius:8px;margin:8px 0}}
</style></head><body>
<h1>📱 朋友圈汇总报告</h1>
<div class="summary"><div class="stats">
<div class="stat"><div class="num">{summary["total_posts"]}</div><div class="label">总动态</div></div>
<div class="stat"><div class="num">{summary["total_images"]}</div><div class="label">图片</div></div>
<div class="stat"><div class="num">{summary.get("local_images_decrypted",0)}</div><div class="label">已解密图片</div></div>
<div class="stat"><div class="num">{summary["total_videos"]}</div><div class="label">视频</div></div>
<div class="stat"><div class="num">{summary["total_likes"]}</div><div class="label">点赞</div></div>
<div class="stat"><div class="num">{summary["total_comments"]}</div><div class="label">评论</div></div>
</div><p style="font-size:12px;color:#999;text-align:center">时间范围: {fmt_time(tr["earliest"])} ~ {fmt_time(tr["latest"])}</p>
<h3 style="margin-top:16px;font-size:14px;color:#666">用户统计</h3>
<table><tr><th>用户</th><th>发帖数</th><th>获赞</th><th>获评论</th></tr>{user_rows}</table></div>
{"".join(posts_html)}
<div class="footer">Generated by WeChat Archive Viewer · {datetime.now().strftime("%Y-%m-%d %H:%M")}</div>
</body></html>'''


sns_service = SnsService()
