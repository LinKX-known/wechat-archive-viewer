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
            try:
                # 始终先用 SQL 快速加载（毫秒级）
                self._preload_via_sql()
                self._preload_users()
                self._loaded = True
                print(f"[sns_service] SQL preload done: {len(self._all_moments)} moments, {len(self._all_users)} users")

                # 后台预缓存前30条朋友圈的图片/视频
                if self._all_moments:
                    from app.services.image_proxy import precache_moments
                    precache_moments(self._all_moments, max_items=30, workers=4)
            except Exception as e:
                print(f"[sns_service] PRELOAD ERROR: {e}")
                import traceback
                traceback.print_exc()
                self._loaded = True  # Mark as loaded even on error to avoid blocking
            finally:
                self._loading = False

            # 然后异步用 wechatauto 增强图片匹配（不阻塞API）
            t = threading.Thread(target=self._enhance_with_wechatauto, daemon=True)
            t.start()

    def _enhance_with_wechatauto(self):
        """后台线程：用 wechatauto 为已有朋友圈数据补充 local_id
        
        NOTE: Disabled because wechatauto's find_local_media uses unreliable
        width/height matching that causes wrong image associations.
        CDN download + ISAAC-64 decrypt is the correct approach.
        """
        pass  # Intentionally disabled - use CDN+ISAAC-64 instead

    def _preload_via_sql(self):
        """兜底：直接读解密后的 sns.db"""
        if not self.sns_db.exists():
            return
        conn = sqlite3.connect(str(self.sns_db))
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT tid, user_name, content FROM SnsTimeLine ORDER BY tid DESC
        """).fetchall()

        # Get likes/comments (batch to avoid SQLite variable limit)
        all_tids = [r["tid"] for r in rows]
        likes_map = {}
        comments_map = {}
        if all_tids:
            batch_size = 500
            for i in range(0, len(all_tids), batch_size):
                batch = all_tids[i:i+batch_size]
                placeholders = ",".join(["?"] * len(batch))
                msg_rows = conn.execute(f"""
                    SELECT feed_id, type, from_username, from_nickname, content, create_time
                    FROM SnsMessage_tmp3 WHERE feed_id IN ({placeholders}) AND del_status = 0
                    ORDER BY create_time ASC
                """, batch).fetchall()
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

        def _append_post(tid, uname, content_xml, from_snapshot=False):
            parsed = self._parse_xml(content_xml)
            ct_match = re.search(r"<createTime>(\d+)</createTime>", content_xml)
            create_time = int(ct_match.group(1)) if ct_match else 0
            cinfo = contact_map.get(uname, {})

            post_likes = likes_map.get(tid, [])
            for lk in post_likes:
                ci = contact_map.get(lk["username"], {})
                lk["display_name"] = ci.get("nick_name", lk["nickname"] or lk["username"])
            post_comments = comments_map.get(tid, [])
            for cm in post_comments:
                ci = contact_map.get(cm["username"], {})
                cm["display_name"] = ci.get("nick_name", cm["nickname"] or cm["username"])

            self._all_moments.append({
                "tid": tid, "user_name": uname,
                "nick_name": cinfo.get("nick_name", uname),
                "avatar": cinfo.get("avatar", ""),
                "create_time": create_time, "text": parsed["text"],
                "images": parsed["images"], "videos": parsed["videos"],
                "location": parsed["location"],
                "likes": post_likes, "comments": post_comments,
                "from_snapshot": from_snapshot,
            })

        for r in rows:
            _append_post(r["tid"], r["user_name"], r["content"] or "")

        # ---- 从快照补回被微信清理掉的历史帖子 ----
        try:
            from app.services.snapshot_service import load_extra_rows, take_snapshot, archive_raw_db
            # 1) 先存档微信【原始加密库】——最后一道保险, 之后任何操作都不会丢原始数据
            archive_raw_db()
            # 2) 再给当前解密内容存一份快照
            take_snapshot()
            existing = set(m["tid"] for m in self._all_moments)
            extra = load_extra_rows(existing)
            for item in extra:
                _append_post(item["tid"], item["u"], item["c"], from_snapshot=True)
            if extra:
                self._all_moments.sort(key=lambda m: m.get("create_time") or 0, reverse=True)
        except Exception as e:
            print(f"[sns_service] snapshot restore failed: {e}")

    def _preload_users(self):
        if not self.sns_db.exists():
            return
        conn = sqlite3.connect(str(self.sns_db))
        conn.text_factory = bytes

        def _ds(v):
            return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

        # ---- 计算"已被微信清理、且快照里也没有"的条数（按 tid 去重）----
        existing_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
        loaded_tids = set(m["tid"] for m in self._all_moments)   # 含快照补回的
        missing_by_user = {}
        missing_detail = {}     # username -> [(ctime, tid)]
        if existing_tids:
            lo, hi = min(existing_tids), max(existing_tids)
            seen_missing = set()
            try:
                for tid, uname, ctime in conn.execute(
                    "SELECT tid, username, create_time FROM SnsTopItem_1"
                ).fetchall():
                    # 只认同 ID 空间(负数大值区间)
                    if not (lo <= tid <= hi):
                        continue
                    if tid in loaded_tids or tid in seen_missing:
                        continue
                    seen_missing.add(tid)
                    u = _ds(uname)
                    missing_by_user[u] = missing_by_user.get(u, 0) + 1
                    missing_detail.setdefault(u, []).append((ctime, tid))
            except Exception as e:
                print(f"[sns_service] SnsTopItem scan failed: {e}")

        self._missing_detail = missing_detail
        print(f"[sns_service] 微信已清理且快照未覆盖: {sum(missing_by_user.values())} 条, "
              f"涉及 {len(missing_by_user)} 个用户")

        conn.close()
        contact_map = self._get_contact_map()

        # ---- 用户统计: 直接按已合并(含快照)的动态聚合, 保证与界面显示一致 ----
        agg = {}
        for m in self._all_moments:
            u = m["user_name"]
            a = agg.get(u)
            if a is None:
                a = {"cnt": 0, "fp": None, "lp": None}
                agg[u] = a
            a["cnt"] += 1
            ct = m.get("create_time") or 0
            if ct:
                if a["fp"] is None or ct < a["fp"]:
                    a["fp"] = ct
                if a["lp"] is None or ct > a["lp"]:
                    a["lp"] = ct

        from collections import Counter
        name_counts = Counter(
            contact_map.get(uname, {}).get("nick_name", uname) for uname in agg
        )

        self._all_users = []
        for uname, a in agg.items():
            cinfo = contact_map.get(uname, {})
            display = cinfo.get("nick_name", uname)
            label = display
            if name_counts[display] > 1:
                label = f"{display}·{uname[-6:]}"

            self._all_users.append({
                "username": uname,
                "usernames": [uname],
                "nick_name": label,
                "raw_nick_name": display,
                "avatar": cinfo.get("avatar", ""),
                "post_count": a["cnt"],
                "first_post": a["fp"],
                "last_post": a["lp"],
                # 已被微信清理且快照未能补回的条数
                "missing_count": missing_by_user.get(uname, 0),
            })

        total_missing = sum(missing_by_user.values())
        if total_missing:
            print(f"[sns_service] {total_missing} posts referenced in SnsTopItem_1 are no longer in SnsTimeLine "
                  f"({len(missing_by_user)} users affected)")

        # ---- 数量下降自动报警(基线对比) ----
        try:
            from app.services.snapshot_service import check_user_regression
            drops = check_user_regression({u["username"]: u["post_count"] for u in self._all_users})
            if drops:
                self._regression_drops = drops
        except Exception as e:
            print(f"[sns_service] regression check failed: {e}")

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

            raw_url = url_m.group(1) if url_m else ""
            is_video = (media_type == "6" or
                        "snsvideodownload" in raw_url or
                        ".mp4" in raw_url)

            # For videos: token is often embedded in the URL itself,
            # and decryption key comes from outer <enc key="..."> tag
            if is_video:
                # Extract token from URL query string if not found in attributes
                # Note: XML uses &amp; instead of &, need to unescape first
                if not token and raw_url:
                    import html as html_mod
                    from urllib.parse import urlparse, parse_qs
                    try:
                        unescaped_url = html_mod.unescape(raw_url)
                        qs = parse_qs(urlparse(unescaped_url).query)
                        token = qs.get('token', [''])[0]
                    except Exception:
                        pass
                # Use enc_key for video decryption
                effective_key = video_enc_key if video_enc_key else isaac_key
            else:
                effective_key = isaac_key

            item = {
                "url": raw_url or None,
                "thumb": thumb_m.group(1) if thumb_m else None,
                "width": int(size_m.group(1)) if size_m else 0,
                "height": int(size_m.group(2)) if size_m else 0,
                "size": int(size_m.group(3)) if size_m and size_m.group(3) else 0,
                "md5": md5_m.group(1) if md5_m else "",
                "local_id": "",
                "token": token,
                "key": str(effective_key),
            }

            if is_video:
                item["is_video"] = True
                # Mark very large videos (>50MB) - can't proxy through API
                if item["size"] > 50 * 1024 * 1024:
                    item["too_large"] = True
                result["videos"].append(item)
            else:
                result["images"].append(item)
        return result

    # ─── API 方法（从内存缓存返回，即时响应） ──────────

    def get_moments(self, limit=50, offset=0, username=None, **kwargs) -> list[dict]:
        # If not loaded yet, trigger preload but don't block
        if not self._loaded:
            self.preload()
            # Wait up to 5 seconds (not 60)
            for _ in range(50):
                if self._loaded:
                    break
                import time
                time.sleep(0.1)

        data = self._all_moments
        if username:
            # Support comma-separated multiple usernames
            usernames = set(username.split(","))
            data = [m for m in data if m["user_name"] in usernames]

        # Time-range filtering (for month navigation)
        start_time = kwargs.get("start_time")
        end_time = kwargs.get("end_time")
        if start_time:
            data = [m for m in data if (m.get("create_time") or 0) >= start_time]
        if end_time:
            data = [m for m in data if (m.get("create_time") or 0) <= end_time]

        return data[offset:offset + limit]

    def get_moments_count(self, username=None, start_time=None, end_time=None) -> int:
        """Total count matching filters (so the UI can show X / Y)."""
        data = self._all_moments
        if username:
            usernames = set(username.split(","))
            data = [m for m in data if m["user_name"] in usernames]
        if start_time:
            data = [m for m in data if (m.get("create_time") or 0) >= start_time]
        if end_time:
            data = [m for m in data if (m.get("create_time") or 0) <= end_time]
        return len(data)

    def get_moments_months(self, username=None) -> list[dict]:
        """Monthly buckets with counts, newest first — powers the month navigator."""
        from datetime import datetime as _dt
        data = self._all_moments
        if username:
            usernames = set(username.split(","))
            data = [m for m in data if m["user_name"] in usernames]

        buckets: dict[str, int] = {}
        for m in data:
            ct = m.get("create_time") or 0
            if not ct:
                continue
            d = _dt.fromtimestamp(ct)
            key = f"{d.year}-{d.month:02d}"
            buckets[key] = buckets.get(key, 0) + 1

        out = []
        for key in sorted(buckets.keys(), reverse=True):
            y, mo = key.split("-")
            y, mo = int(y), int(mo)
            start = int(_dt(y, mo, 1).timestamp())
            end = int(_dt(y + 1, 1, 1).timestamp()) - 1 if mo == 12 else int(_dt(y, mo + 1, 1).timestamp()) - 1
            out.append({"month": key, "count": buckets[key], "start_time": start, "end_time": end})
        return out

    def get_moment_users(self) -> list[dict]:
        if not self._loaded:
            self.preload()
            for _ in range(50):
                if self._loaded:
                    break
                import time
                time.sleep(0.1)
        return self._all_users

    def get_missing_posts(self, username=None) -> dict:
        """返回微信已清理、快照也未覆盖的帖子清单（按时间倒序），用于指导重新拉取"""
        from datetime import datetime as _dt
        detail = getattr(self, "_missing_detail", {}) or {}
        if username:
            items = list(detail.get(username, []))
        else:
            items = [x for lst in detail.values() for x in lst]

        out = []
        for ct, tid in sorted(items, key=lambda x: x[0] or 0, reverse=True):
            d = _dt.fromtimestamp(ct) if ct else None
            out.append({
                "date": d.strftime('%Y-%m-%d %H:%M') if d else None,
                "month": d.strftime('%Y-%m') if d else None,
                "tid": tid,
            })

        # 按月汇总，方便去微信里定点翻找
        from collections import Counter
        by_month = Counter(o["month"] for o in out if o["month"])
        return {
            "username": username,
            "total": len(out),
            "by_month": dict(sorted(by_month.items(), reverse=True)),
            "items": out[:2000],
        }

    def get_moments_summary(self, username=None, **kwargs) -> dict:
        # 全量统计（不能用分页 limit，否则会被截断成假数字）
        if not self._loaded:
            self.preload()
            import time
            for _ in range(50):
                if self._loaded:
                    break
                time.sleep(0.1)
        moments = self._all_moments
        if username:
            usernames = set(username.split(","))
            moments = [m for m in moments if m["user_name"] in usernames]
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
