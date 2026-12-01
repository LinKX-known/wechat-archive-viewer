"""图片代理服务 - 使用 wechatauto-replica 解密本地朋友圈缓存"""
import hashlib
import io
import os
import re
import struct
import urllib.request
import ssl
from pathlib import Path
from typing import Optional

# ─── 路径配置 ────────────────────────────────────────

_this_file = Path(__file__).resolve()
PROJECT_ROOT = _this_file.parent.parent.parent
CACHE_DIR = PROJECT_ROOT / "image_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# ─── 密钥管理 ────────────────────────────────────────

_aes_key: Optional[str] = None
_xor_key: Optional[int] = None


def _load_keys():
    global _aes_key, _xor_key
    if _aes_key is not None:
        return

    keys_file = PROJECT_ROOT / "image_keys.json"
    if keys_file.exists():
        import json
        try:
            data = json.loads(keys_file.read_text())
            _aes_key = data.get("aes_key") or data.get("image_key")
            _xor_key = int(data.get("xor_key", 0))
            if _aes_key:
                return
        except Exception:
            pass

    try:
        from wechatauto import MediaDownloader, WeChatDB
        db = WeChatDB()
        md = MediaDownloader(db)
        result = md.detect_image_key()
        if isinstance(result, tuple) and len(result) >= 2:
            _aes_key = str(result[0])
            _xor_key = int(result[1])
            import json
            keys_file.write_text(json.dumps({"aes_key": _aes_key, "xor_key": _xor_key}))
            return
    except Exception:
        pass


def get_keys() -> tuple:
    _load_keys()
    return _aes_key, _xor_key


# ─── wechatauto MomentDB 集成 ────────────────────────

_moment_db = None
_media_downloader = None


def _get_moment_db():
    global _moment_db, _media_downloader
    if _moment_db is not None:
        return _moment_db, _media_downloader
    try:
        from wechatauto import WeChatDB, MomentDB, MediaDownloader
        db = WeChatDB()
        _moment_db = MomentDB(db)
        _media_downloader = MediaDownloader(db, image_key=_aes_key) if _aes_key else MediaDownloader(db)
        return _moment_db, _media_downloader
    except Exception as e:
        return None, None


# ─── 本地缓存索引（按宽高匹配） ──────────────────────

_dims_index: Optional[dict] = None  # (width, height) -> [(plain_size, path)]
_cache_built = False


def _build_dims_index():
    """解密所有本地 SNS 缓存图片，建立 (width,height) -> path 索引"""
    global _dims_index, _cache_built
    if _cache_built:
        return

    _dims_index = {}
    aes_key, xor_key = get_keys()
    if not aes_key:
        _cache_built = True
        return

    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from PIL import Image

        wx_data = Path(os.getenv(
            "WX_DATA_DIR",
            r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5"
        ))

        V2_MAGIC = b"\x07\x08\x56\x32\x08\x07"
        aes_key_bytes = aes_key.encode() if isinstance(aes_key, str) else aes_key

        def aligned_aes(s):
            return s + (16 - s % 16) if s % 16 else s + 16

        def decrypt_v2(data):
            if len(data) < 31 or data[:6] != V2_MAGIC:
                return None
            try:
                aes_size, xor_size = struct.unpack_from("<LL", data, 6)
                aes_blk = aligned_aes(aes_size)
                off = 15
                aes_data = data[off:off + aes_blk]
                off += aes_blk
                raw_data = data[off:len(data) - xor_size]
                xor_data = data[len(data) - xor_size:]
                dec = Cipher(algorithms.AES(aes_key_bytes), modes.ECB()).decryptor()
                pt = dec.update(aes_data) + dec.finalize()
                pad = pt[-1] if pt else 0
                if 1 <= pad <= 16 and all(b == pad for b in pt[-pad:]):
                    pt = pt[:-pad]
                out = pt + raw_data + bytes(b ^ (xor_key & 0xFF) for b in xor_data)
                # Trim footer
                if out[:2] == b'\xff\xd8':
                    idx = out.rfind(b'\xff\xd9')
                    if 0 < idx < len(out) - 2:
                        out = out[:idx + 2]
                elif out[:4] == b'\x89PNG':
                    idx = out.rfind(b'IEND')
                    if idx > 0:
                        end = idx + 8
                        if end < len(out):
                            out = out[:end]
                return out
            except Exception:
                return None

        count = 0
        for month_dir in wx_data.glob("cache/*/Sns/Img"):
            for f in month_dir.rglob("*"):
                if not f.is_file() or f.stat().st_size < 100:
                    continue
                try:
                    data = f.read_bytes()
                    decrypted = decrypt_v2(data)
                    if decrypted and decrypted[:2] == b'\xff\xd8':
                        img = Image.open(io.BytesIO(decrypted))
                        w, h = img.size
                        plain_size = len(decrypted)
                        _dims_index.setdefault((w, h), []).append((plain_size, str(f), decrypted))
                        count += 1
                except Exception:
                    continue

        print(f"[image_proxy] Built dims index: {count} images, {len(_dims_index)} unique dimensions")
    except Exception as e:
        print(f"[image_proxy] Failed to build dims index: {e}")

    _cache_built = True


def _find_by_dimensions(width: int, height: int, cdn_size: int = 0) -> Optional[bytes]:
    """根据宽高在本地缓存中查找匹配的图片"""
    _build_dims_index()
    if not _dims_index:
        return None

    candidates = _dims_index.get((width, height), [])
    if not candidates:
        return None

    if len(candidates) == 1:
        return candidates[0][2]  # decrypted bytes

    # Multiple candidates: pick closest size match
    if cdn_size > 0:
        candidates.sort(key=lambda c: abs(c[0] - cdn_size))
    return candidates[0][2]


# ─── CDN 代理（兜底） ────────────────────────────────

_ctx = ssl.create_default_context()
_ctx.check_hostname = False
_ctx.verify_mode = ssl.CERT_NONE

_CDN_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


def _fetch_cdn(url: str) -> Optional[bytes]:
    """尝试从 CDN 获取图片"""
    cache_file = CACHE_DIR / hashlib.md5(url.encode()).hexdigest()[:2] / hashlib.md5(url.encode()).hexdigest()
    if cache_file.exists() and cache_file.stat().st_size > 100:
        return cache_file.read_bytes()

    urls_to_try = [url]
    if url.startswith("http://"):
        urls_to_try.append("https://" + url[7:])
    if "szmmsns.qpic.cn" in url:
        urls_to_try.append(url.replace("szmmsns.qpic.cn", "shmmsns.qpic.cn"))

    for try_url in urls_to_try:
        try:
            req = urllib.request.Request(try_url, headers=_CDN_HEADERS)
            resp = urllib.request.urlopen(req, timeout=8, context=_ctx)
            data = resp.read()
            ct = resp.headers.get("Content-Type", "")
            if len(data) > 100 and ("image" in ct or "octet" in ct or data[:2] == b'\xff\xd8' or data[:4] == b'\x89PNG'):
                if len(data) < 8000 and data[:4] == b'\x89PNG':
                    continue
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_bytes(data)
                return data
        except Exception:
            continue
    return None


# ─── 主入口 ──────────────────────────────────────────

def fetch_image(url: str, width: int = 0, height: int = 0, cdn_size: int = 0) -> Optional[bytes]:
    """
    获取图片：
    1. 本地缓存（按宽高匹配解密）
    2. CDN 代理（兜底）
    """
    if not url:
        return None

    # 1. 尝试本地缓存（按宽高匹配）
    if width and height:
        local = _find_by_dimensions(width, height, cdn_size)
        if local:
            return local

    # 2. CDN 代理
    return _fetch_cdn(url)


def fetch_image_by_url_only(url: str) -> Optional[bytes]:
    """仅通过 URL 获取图片（无宽高信息时的兜底）"""
    if not url:
        return None
    return _fetch_cdn(url)


def get_cache_stats() -> dict:
    total = 0
    size = 0
    for f in CACHE_DIR.rglob("*"):
        if f.is_file():
            total += 1
            size += f.stat().st_size
    dims_count = len(_dims_index) if _dims_index else 0
    return {
        "cached_files": total,
        "cache_size_mb": round(size / 1024 / 1024, 2),
        "cache_dir": str(CACHE_DIR),
        "local_dims_indexed": dims_count,
        "keys_loaded": _aes_key is not None,
    }
