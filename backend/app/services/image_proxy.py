"""图片代理服务 - 尝试获取微信CDN图片并本地缓存"""
import hashlib
import os
import urllib.request
import ssl
from pathlib import Path
from typing import Optional

# 缓存目录 - 使用绝对路径
_this_file = Path(__file__).resolve()
CACHE_DIR = _this_file.parent.parent.parent / "image_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

_ctx = ssl.create_default_context()
_ctx.check_hostname = False
_ctx.verify_mode = ssl.CERT_NONE

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


def _cache_path(url: str) -> Path:
    """根据 URL 生成缓存文件路径"""
    h = hashlib.md5(url.encode()).hexdigest()
    return CACHE_DIR / f"{h[:2]}" / f"{h}"


def fetch_image(url: str) -> Optional[bytes]:
    """尝试获取图片，优先从缓存读取"""
    if not url:
        return None

    cache_file = _cache_path(url)
    if cache_file.exists() and cache_file.stat().st_size > 0:
        return cache_file.read_bytes()

    # 尝试多个域名变体
    urls_to_try = [url]
    if url.startswith("http://"):
        urls_to_try.append("https://" + url[7:])
    # 尝试 sh 域名（部分图片在 sh 节点可用）
    if "szmmsns.qpic.cn" in url:
        urls_to_try.append(url.replace("szmmsns.qpic.cn", "shmmsns.qpic.cn"))
        urls_to_try.append(url.replace("szmmsns.qpic.cn", "shmmsns.qpic.cn").replace("http://", "https://"))

    for try_url in urls_to_try:
        try:
            req = urllib.request.Request(try_url, headers=_HEADERS)
            resp = urllib.request.urlopen(req, timeout=8, context=_ctx)
            data = resp.read()
            ct = resp.headers.get("Content-Type", "")
            if len(data) > 100 and ("image" in ct or "octet" in ct or data[:4] in (b'\xff\xd8\xff\xe0', b'\xff\xd8\xff\xe1', b'\x89PNG')):
                # 检测微信占位图：小尺寸 PNG（<8KB）通常是"图片已过期"占位符
                # JPEG 不做此检测，因为缩略图本身就可能很小
                if len(data) < 8000 and data[:4] == b'\x89PNG':
                    continue
                # 缓存到本地
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_bytes(data)
                return data
        except Exception:
            continue

    return None


def get_cache_stats() -> dict:
    """获取缓存统计"""
    total = 0
    size = 0
    for f in CACHE_DIR.rglob("*"):
        if f.is_file():
            total += 1
            size += f.stat().st_size
    return {"cached_files": total, "cache_size_mb": round(size / 1024 / 1024, 2), "cache_dir": str(CACHE_DIR)}
