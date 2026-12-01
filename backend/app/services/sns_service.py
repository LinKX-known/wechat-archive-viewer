"""朋友圈数据服务 - 启动时预加载到内存，API即时返回"""
import sqlite3
import re
import os
import hashlib
import threading
from pathlib import Path
from typing import Optional
from datetime import datetime

from app.core.config import settings


class SnsService:
    def __init__(self):
        self.sns_db = settings.decrypted_db_path / "sns" / "sns.db"
        self.contact_db = settings.contact_db
        self._contact_cache = None

        # 内存缓存
        self._all_moments: list[dict] = []
        self._all_users: list[dict] = []
        self._loaded = False
        self._loading = False
        self._load_lock = threading.Lock()

    # ─── 预加载 ────────────────────────────────────────

    def preload(self):
        """在后台线程中预加载所有朋友圈数据"""
        if self._loaded or self._loading:
            return
        t = threading.Thread(target=self._do_preload, daemon=True)
        t.start()

    def _do_preload(self):
        with self._load_lock:
            if self._loaded:
                return
            self._loading = True
            print("[sns_service] Preloading moments data...")

            # 始终先用 SQL 快速加载（毫秒级）
            self._preload_via_sql()
            self._preload_users()
            self._loaded = True
            self._loading = False
            print(f"[sns_service] SQL preload done: {len(self._all_moments)} moments, {len(self._all_users)} users")

            # 然后异步用 wechatauto 增强图片匹配（不阻塞API）
            t = threading.Thread(target=self._enhance_with_wechatauto, daemon=True)
            t.start()

    def _enhance_with_wechatauto(self):
        """后台线程：用 wechatauto 为已有朋友圈数据补充 local_id"""
        try:
            print("[sns_service] Starting wechatauto enhancement...")
            from wechatauto import WeChatDB, MomentDB, MediaDownloader

            db = WeChatDB()
            moment_db = MomentDB(db)

            keys_file = Path(__file__).resolve().parent.parent.parent / "image_keys.json"
            aes_key = None
            if keys_file.exists():
                import json as _json
                data = _json.loads(keys_file.read_text())
                aes_key = data.get("aes_key") or data.get("image_key")

            media_dl = MediaDownloader(db, image_key=aes_key) if aes_key else MediaDownloader(db)
            if not aes_key:
                try:
                    result = media_dl.detect_image_key()
                    if isinstance(result, tuple) and len(result) >= 2:
                        import json as _json
                        keys_file.write_text(_json.dumps({"aes_key": str(result[0]), "xor_key": int(result[1])}))
                except Exception:
                    pass

            # Get moments from wechatauto (this is the slow part)
            wa_moments = moment_db.get_moments(limit=2000)
            print(f"[sns_service] wechatauto returned {len(wa_moments)} moments, matching images...")

            # Build a lookup: create_time -> wechatauto moment
            wa_by_time = {}
            for wm in wa_moments:
                ct = wm.get("create_time", 0)
                if ct:
                    wa_by_time[ct] = wm

            # Match and enhance
            enhanced_imgs = 0
            enhanced_vids = 0
            for m in self._all_moments:
                ct = m.get("create_time", 0)
                wm = wa_by_time.get(ct)
                if not wm:
                    continue

                wa_images = wm.get("images", [])
                for i, img in enumerate(m.get("images", [])):
                    if img.get("local_id"):
                        continue
                    if i < len(wa_images):
                        wimg = wa_images[i]
                        md5_val = wimg.get("md5", "")
                        size = wimg.get("size", 0)
                        width = wimg.get("width", 0)
                        height = wimg.get("height", 0)
                        try:
                            local_path = moment_db.find_local_media(md5_val, kind="image", size=size, width=width, height=height)
                            if local_path and media_dl:
                                decrypted = media_dl.decrypt_image(local_path)
                                if decrypted and len(decrypted) > 100:
                                    lid = hashlib.md5(local_path.encode()).hexdigest()[:16]
                                    from app.services.image_proxy import _media_index
                                    _media_index[lid] = {
                                        "path": local_path, "type": "image",
                                        "width": width, "height": height,
                                        "size": len(decrypted), "data": decrypted,
                                    }
                                    img["local_id"] = lid
                                    enhanced_imgs += 1
                        except Exception:
                            pass

                wa_videos = wm.get("videos", [])
                for i, vid in enumerate(m.get("videos", [])):
                    if vid.get("local_id"):
                        continue
                    if i < len(wa_videos):
                        wvid = wa_videos[i]
                        md5_val = wvid.get("md5", "")
                        size = wvid.get("size", 0)
                        try:
                            local_path = moment_db.find_local_media(md5_val, kind="video", size=size)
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
                                vdata = Path(local_path).read_bytes()
                                if vdata[:6] == b"\x07\x08\x56\x32\x08\x07" and media_dl:
                                    dec = media_dl.decrypt_image(local_path)
                                    if dec:
                                        vdata = dec
                                lid = hashlib.md5(local_path.encode()).hexdigest()[:16]
                                from app.services.image_proxy import _media_index
                                _media_index[lid] = {
                                    "path": local_path, "type": "video",
                                    "width": wvid.get("width", 0), "height": wvid.get("height", 0),
                                    "size": len(vdata), "data": vdata,
                                }
                                vid["local_id"] = lid
                                enhanced_vids += 1
                        except Exception:
                            pass

            print(f"[sns_service] Enhancement done: +{enhanced_imgs} images, +{enhanced_vids} videos matched")
        except Exception as e:
            print(f"[sns_service] Enhancement failed: {e}")

    def _preload_via_sql(self):
        """兜底：直接读解密后的 sns.db"""
        if not self.sns_db.exists():
            return
        conn = sqlite3.connect(str(self.sns_db))
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT tid, user_name, content FROM SnsTimeLine ORDER BY tid DESC
        """).fetchall()

        # Get likes/comments
        all_tids = [r["tid"] for r in rows]
        likes_map = {}
        comments_map = {}
        if all_tids:
            placeholders = ",".join(["?"] * len(all_tids))
            msg_rows = conn.execute(f"""
                SELECT feed_id, type, from_username, from_nickname, content, create_time
                FROM SnsMessage_tmp3 WHERE feed_id IN ({placeholders}) AND del_status = 0
                ORDER BY create_time ASC
            """, all_tids).fetchall()
            for mr in msg_rows:
                fid = mr["feed_id"]
                if mr["type"] == 1:
                    likes_map.setdefault(fid, []).append({"username": mr["from_username"], "nickname": mr["from_nickname"]})
                elif mr["type"] == 2:
                    comments_map.setdefault(fid, []).append({
                        "username": mr["from_username"], "nickname": mr["from_nickname"],
                        "content": mr["content"] or "", "create_time": mr["create_time"],
                    })
        conn.close()

        contact_map = self._get_contact_map()
        for r in rows:
            content_xml = r["content"] or ""
            parsed = self._parse_xml(content_xml)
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

            self._all_moments.append({
                "tid": r["tid"], "user_name": uname,
                "nick_name": cinfo.get("nick_name", uname),
                "avatar": cinfo.get("avatar", ""),
                "create_time": create_time, "text": parsed["text"],
                "images": parsed["images"], "videos": parsed["videos"],
                "location": parsed["location"],
                "likes": post_likes, "comments": post_comments,
            })

    def _preload_users(self):
        if not self.sns_db.exists():
            return
        conn = sqlite3.connect(str(self.sns_db))
        rows = conn.execute("""
            SELECT user_name, COUNT(*) as cnt,
                   MIN(CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12,
                       INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER)) as fp,
                   MAX(CAST(SUBSTR(content, INSTR(content, '<createTime>') + 12,
                       INSTR(SUBSTR(content, INSTR(content, '<createTime>') + 12), '</') - 1) AS INTEGER)) as lp
            FROM SnsTimeLine GROUP BY user_name ORDER BY cnt DESC
        """).fetchall()
        conn.close()
        contact_map = self._get_contact_map()
        self._all_users = [{
            "username": r[0], "nick_name": contact_map.get(r[0], {}).get("nick_name", r[0]),
            "avatar": contact_map.get(r[0], {}).get("avatar", ""),
            "post_count": r[1], "first_post": r[2], "last_post": r[3],
        } for r in rows]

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
            r["username"]: {"nick_name": r["remark"] or r["nick_name"] or r["username"], "avatar": r["big_head_url"] or ""}
            for r in rows
        }
        return self._contact_cache

    @staticmethod
    def _parse_xml(xml: str) -> dict:
        result = {"text": "", "images": [], "videos": [], "location": None}
        m = re.search(r'<contentDesc><!\[CDATA\[([\s\S]*?)\]\]></contentDesc>', xml)
        if not m:
            m = re.search(r'<contentDesc>([^<]*)</contentDesc>', xml)
        result["text"] = m.group(1).strip() if m else ""

        loc = re.search(r'<location[^>]*poiName="([^"]*)"', xml)
        if loc and loc.group(1):
            result["location"] = loc.group(1)

        # Extract video enc key from outer <enc key="..."> tag
        enc_key_match = re.search(r'<enc\s+key="(\d+)"', xml)
        video_enc_key = int(enc_key_match.group(1)) if enc_key_match else 0

        for block in re.findall(r'<media>([\s\S]*?)</media>', xml):
            mt = re.search(r'<type>(\d+)</type>', block)
            media_type = mt.group(1) if mt else "2"
            url_m = re.search(r'<url[^>]*>(https?://[^<]+)</url>', block)
            thumb_m = re.search(r'<thumb[^>]*>(https?://[^<]+)</thumb>', block)
            size_m = re.search(r'<size\s+width="(\d+)"\s+height="(\d+)"(?:\s+totalSize="(\d+)")?', block)
            md5_m = re.search(r'<url[^>]*md5="([^"]*)"', block)
            # Extract token and key from url tag attributes
            url_tag = re.search(r'<url([^>]*)>', block)
            token = ""
            isaac_key = 0
            if url_tag:
                token_m = re.search(r'token="([^"]*)"', url_tag.group(1))
                key_m = re.search(r'key="([^"]*)"', url_tag.group(1))
                if token_m:
                    token = token_m.group(1)
                if key_m:
                    try:
                        isaac_key = int(key_m.group(1))
                    except ValueError:
                        pass
            # Also check for <token> and <key> child elements
            if not token:
                token_m2 = re.search(r'<token>([^<]*)</token>', block)
                if token_m2:
                    token = token_m2.group(1)
            if not isaac_key:
                key_m2 = re.search(r'<key>(\d+)</key>', block)
                if key_m2:
                    isaac_key = int(key_m2.group(1))

            item = {
                "url": url_m.group(1) if url_m else None,
                "thumb": thumb_m.group(1) if thumb_m else None,
                "width": int(size_m.group(1)) if size_m else 0,
                "height": int(size_m.group(2)) if size_m else 0,
                "size": int(size_m.group(3)) if size_m and size_m.group(3) else 0,
                "md5": md5_m.group(1) if md5_m else "",
                "local_id": "",
                "token": token,
                "key": isaac_key,
            }

            if media_type == "6" or "snsvideodownload" in (url_m.group(1) if url_m else ""):
                # Video: use enc key from outer XML if available
                item["key"] = video_enc_key if video_enc_key else isaac_key
                item["is_video"] = True
                result["videos"].append(item)
            else:
                result["images"].append(item)
        return result

    # ─── API 方法（从内存缓存返回，即时响应） ──────────

    def get_moments(self, limit=50, offset=0, username=None, **kwargs) -> list[dict]:
        # 如果还没加载完，触发加载并等待
        if not self._loaded:
            self.preload()
            # 等待最多60秒
            for _ in range(600):
                if self._loaded:
                    break
                import time
                time.sleep(0.1)

        data = self._all_moments
        if username:
            data = [m for m in data if m["user_name"] == username]
        return data[offset:offset + limit]

    def get_moment_users(self) -> list[dict]:
        if not self._loaded:
            self.preload()
            for _ in range(600):
                if self._loaded:
                    break
                import time
                time.sleep(0.1)
        return self._all_users

    def get_moments_summary(self, username=None, **kwargs) -> dict:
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
            "total_posts": total_posts, "total_images": total_images, "total_videos": total_videos,
            "total_likes": total_likes, "total_comments": total_comments,
            "local_images_decrypted": local_images, "local_videos_decrypted": local_videos,
            "unique_users": len(user_stats),
            "time_range": {"earliest": min(times) if times else None, "latest": max(times) if times else None},
            "user_stats": sorted(user_stats.values(), key=lambda x: x["posts"], reverse=True)[:20],
            "top_posts": [{"nick_name": p["nick_name"], "text": p["text"][:100], "create_time": p["create_time"],
                           "likes": len(p["likes"]), "comments": len(p["comments"]), "images": len(p["images"])}
                          for p in top_posts],
        }

    def export_moments_html(self, username=None, limit=500, **kwargs) -> str:
        moments = self.get_moments(limit=limit, username=username)
        summary = self.get_moments_summary(username=username)

        def fmt(ts):
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""
        def esc(s):
            return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

        posts = []
        for m in moments:
            imgs = ""
            for img in m["images"][:9]:
                lid = img.get("local_id", "")
                src = f"/api/media/{lid}" if lid else ""
                if src:
                    imgs += f'<div class="iw"><img src="{src}" loading="lazy" onerror="this.parentElement.style.display=\'none\'"/></div>'
            cols = 1 if len(m["images"]) == 1 else (2 if len(m["images"]) <= 4 else 3)
            imgs_html = f'<div class="ig" style="grid-template-columns:repeat({cols},1fr)">{imgs}</div>' if imgs else ""
            likes_html = f'<div class="lk">❤️ {", ".join(esc(l["display_name"]) for l in m["likes"][:20])}</div>' if m["likes"] else ""
            cmts = "".join(f'<div class="cm"><b>{esc(c["display_name"])}</b>: {esc(c["content"])}</div>' for c in m["comments"])
            cmts_html = f'<div class="cms">{cmts}</div>' if cmts else ""
            loc_html = f'<div class="loc">📍 {esc(m["location"])}</div>' if m.get("location") else ""
            posts.append(f'<div class="p"><div class="ph"><div class="av">{esc(m["nick_name"][0])}</div><div><div class="nn">{esc(m["nick_name"])}</div><div class="tm">{fmt(m["create_time"])}</div></div></div><div class="tx">{esc(m["text"]).replace(chr(10),"<br>")}</div>{imgs_html}{loc_html}{likes_html}{cmts_html}</div>')

        ur = "".join(f'<tr><td>{esc(u["nick_name"])}</td><td>{u["posts"]}</td><td>{u["likes_received"]}</td><td>{u["comments_received"]}</td></tr>' for u in summary["user_stats"])
        tr = summary["time_range"]
        return f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>朋友圈汇总</title>
<style>*{{box-sizing:border-box;margin:0;padding:0}}body{{font-family:-apple-system,'PingFang SC',sans-serif;background:#f5f5f5;color:#333;padding:20px;max-width:800px;margin:0 auto}}h1{{text-align:center;margin:20px 0;color:#07c160}}.s{{background:#fff;border-radius:12px;padding:24px;margin-bottom:24px;box-shadow:0 2px 8px rgba(0,0,0,.08)}}.st{{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:16px;margin:16px 0}}.si{{text-align:center}}.si .n{{font-size:24px;font-weight:bold;color:#07c160}}.si .l{{font-size:11px;color:#999}}table{{width:100%;border-collapse:collapse;margin-top:12px}}th,td{{padding:8px;text-align:left;border-bottom:1px solid #eee}}th{{background:#f9f9f9;font-size:13px;color:#666}}.p{{background:#fff;border-radius:12px;padding:16px;margin-bottom:12px;box-shadow:0 1px 4px rgba(0,0,0,.06)}}.ph{{display:flex;align-items:center;gap:10px;margin-bottom:10px}}.av{{width:40px;height:40px;border-radius:8px;background:linear-gradient(135deg,#07c160,#06ad56);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:bold}}.nn{{font-weight:600;font-size:14px}}.tm{{font-size:11px;color:#999}}.tx{{font-size:14px;line-height:1.6;margin-bottom:10px;white-space:pre-wrap}}.ig{{display:grid;gap:4px;margin-bottom:10px}}.iw{{aspect-ratio:1;overflow:hidden;border-radius:6px}}.iw img{{width:100%;height:100%;object-fit:cover}}.loc{{font-size:12px;color:#07c160;margin-bottom:8px}}.lk{{font-size:12px;color:#e74c3c;background:#fef2f2;padding:6px 10px;border-radius:6px;margin-bottom:6px}}.cms{{border-top:1px solid #f0f0f0;padding-top:8px}}.cm{{font-size:13px;padding:4px 0}}.cm b{{color:#576b95}}.ft{{text-align:center;color:#999;font-size:12px;margin:24px 0}}</style></head><body>
<h1>📱 朋友圈汇总报告</h1><div class="s"><div class="st"><div class="si"><div class="n">{summary["total_posts"]}</div><div class="l">动态</div></div><div class="si"><div class="n">{summary["total_images"]}</div><div class="l">图片</div></div><div class="si"><div class="n">{summary.get("local_images_decrypted",0)}</div><div class="l">已解密</div></div><div class="si"><div class="n">{summary["total_videos"]}</div><div class="l">视频</div></div><div class="si"><div class="n">{summary["total_likes"]}</div><div class="l">点赞</div></div><div class="si"><div class="n">{summary["total_comments"]}</div><div class="l">评论</div></div></div><p style="font-size:12px;color:#999;text-align:center">{fmt(tr["earliest"])} ~ {fmt(tr["latest"])}</p><h3 style="margin-top:16px;font-size:14px;color:#666">用户统计</h3><table><tr><th>用户</th><th>发帖</th><th>获赞</th><th>评论</th></tr>{ur}</table></div>{"".join(posts)}<div class="ft">WeChat Archive Viewer · {datetime.now().strftime("%Y-%m-%d %H:%M")}</div></body></html>'''


sns_service = SnsService()
