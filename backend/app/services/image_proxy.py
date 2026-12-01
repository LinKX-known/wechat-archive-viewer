"""
图片/视频代理服务

策略：
1. 启动时解密所有本地 SNS 缓存图片，建立完整索引
2. 每张图片分配一个稳定的本地 ID（基于文件路径 hash）
3. 前端通过本地 ID 请求图片，不依赖 CDN URL
4. CDN URL 仅作为兜底（少数未过期的可直接访问）
5. 视频同理
"""
import hashlib
import io
import os
import re
import struct
import urllib.request
import ssl
from pathlib import Path
from typing import Optional

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# ─── 路径配置 ────────────────────────────────────────

_this_file = Path(__file__).resolve()
PROJECT_ROOT = _this_file.parent.parent.parent
CACHE_DIR = PROJECT_ROOT / "image_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

WX_DATA_DIR = Path(os.getenv(
    "WX_DATA_DIR",
    r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5"
))

KEYS_FILE = PROJECT_ROOT / "image_keys.json"

# ─── V2 解密 ─────────────────────────────────────────

V2_MAGIC = b"\x07\x08\x56\x32\x08\x07"
_aes_key: Optional[bytes] = None
_xor_key: Optional[int] = None


def _load_keys():
    global _aes_key, _xor_key
    if _aes_key is not None:
        return
    if KEYS_FILE.exists():
        import json
        try:
            data = json.loads(KEYS_FILE.read_text())
            k = data.get("aes_key") or data.get("image_key")
            if k:
                _aes_key = k.encode() if isinstance(k, str) else k
                _xor_key = int(data.get("xor_key", 0))
                return
        except Exception:
            pass
    try:
        from wechatauto import MediaDownloader, WeChatDB
        result = MediaDownloader(WeChatDB()).detect_image_key()
        if isinstance(result, tuple) and len(result) >= 2:
            _aes_key = str(result[0]).encode()
            _xor_key = int(result[1])
            import json
            KEYS_FILE.write_text(json.dumps({
                "aes_key": result[0] if isinstance(result[0], str) else result[0].decode(),
                "xor_key": result[1],
            }))
    except Exception:
        pass


def _decrypt_v2(data: bytes) -> Optional[bytes]:
    if _aes_key is None or _xor_key is None:
        return None
    if len(data) < 31 or data[:6] != V2_MAGIC:
        return None
    try:
        aes_size, xor_size = struct.unpack_from("<LL", data, 6)
        aes_blk = aes_size + (16 - aes_size % 16) if aes_size % 16 else aes_size + 16
        off = 15
        dec = Cipher(algorithms.AES(_aes_key), modes.ECB()).decryptor()
        pt = dec.update(data[off:off + aes_blk]) + dec.finalize()
        pad = pt[-1] if pt else 0
        if 1 <= pad <= 16 and all(b == pad for b in pt[-pad:]):
            pt = pt[:-pad]
        off += aes_blk
        raw = data[off:len(data) - xor_size]
        xored = bytes(b ^ (_xor_key & 0xFF) for b in data[len(data) - xor_size:])
        out = pt + raw + xored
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


# ─── 本地媒体索引 ────────────────────────────────────

# local_id -> {path, type, width, height, size, decrypted_data}
_media_index: dict = {}
_index_built = False


def _make_local_id(file_path: str) -> str:
    """生成稳定的本地 ID"""
    return hashlib.md5(file_path.encode()).hexdigest()[:16]


def build_media_index():
    """扫描并解密所有本地 SNS 缓存图片和视频"""
    global _index_built
    if _index_built:
        return
    _load_keys()

    from PIL import Image

    count_img = 0
    count_vid = 0

    # Images
    for month_dir in sorted(WX_DATA_DIR.glob("cache/*/Sns/Img")):
        for f in sorted(month_dir.rglob("*")):
            if not f.is_file() or f.stat().st_size < 100:
                continue
            data = f.read_bytes()
            decrypted = _decrypt_v2(data)
            if not decrypted or len(decrypted) < 100:
                continue
            w, h = 0, 0
            if decrypted[:2] == b'\xff\xd8' or decrypted[:4] == b'\x89PNG':
                try:
                    img = Image.open(io.BytesIO(decrypted))
                    w, h = img.size
                except Exception:
                    pass
            lid = _make_local_id(str(f))
            _media_index[lid] = {
                "path": str(f),
                "type": "image",
                "width": w,
                "height": h,
                "size": len(decrypted),
                "data": decrypted,
            }
            count_img += 1

    # Videos
    for month_dir in sorted(WX_DATA_DIR.glob("cache/*/Sns/Video")):
        for f in sorted(month_dir.rglob("*")):
            if not f.is_file() or f.stat().st_size < 100:
                continue
            data = f.read_bytes()
            # Video files may also be V2 encrypted or plain
            decrypted = _decrypt_v2(data)
            if decrypted and len(decrypted) > 100:
                lid = _make_local_id(str(f))
                _media_index[lid] = {
                    "path": str(f),
                    "type": "video",
                    "width": 0,
                    "height": 0,
                    "size": len(decrypted),
                    "data": decrypted,
                }
                count_vid += 1
            elif data[:4] in (b'\x00\x00\x00\x1c', b'\x00\x00\x00\x20', b'\x00\x00\x00\x18'):
                # MP4 container (ftyp box)
                lid = _make_local_id(str(f))
                _media_index[lid] = {
                    "path": str(f),
                    "type": "video",
                    "width": 0,
                    "height": 0,
                    "size": len(data),
                    "data": data,
                }
                count_vid += 1

    print(f"[image_proxy] Media index built: {count_img} images, {count_vid} videos")
    _index_built = True


def get_media_by_id(local_id: str) -> Optional[dict]:
    """根据本地 ID 获取媒体数据"""
    build_media_index()
    return _media_index.get(local_id)


def get_all_media(media_type: str = "image") -> list[dict]:
    """获取所有媒体的元数据列表（不含实际数据）"""
    build_media_index()
    result = []
    for lid, info in _media_index.items():
        if info["type"] == media_type:
            result.append({
                "local_id": lid,
                "type": info["type"],
                "width": info["width"],
                "height": info["height"],
                "size": info["size"],
            })
    return result


# ─── CDN 代理（兜底） ────────────────────────────────

_ctx = ssl.create_default_context()
_ctx.check_hostname = False
_ctx.verify_mode = ssl.CERT_NONE

_CDN_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


def _fetch_cdn(url: str) -> Optional[bytes]:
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
            if len(data) > 100 and (data[:2] == b'\xff\xd8' or data[:4] == b'\x89PNG'):
                if len(data) < 8000 and data[:4] == b'\x89PNG':
                    continue
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_bytes(data)
                return data
        except Exception:
            continue
    return None


# ─── 主入口 ──────────────────────────────────────────

def fetch_image(url: str = "", local_id: str = "", **kwargs) -> Optional[bytes]:
    """获取图片：优先本地 ID → CDN 兜底"""
    # 1. 本地 ID 直接获取
    if local_id:
        info = get_media_by_id(local_id)
        if info and info["data"]:
            return info["data"]

    # 2. CDN 兜底
    if url:
        return _fetch_cdn(url)

    return None


def get_cache_stats() -> dict:
    build_media_index()
    total_cached = sum(1 for f in CACHE_DIR.rglob("*") if f.is_file())
    cache_size = sum(f.stat().st_size for f in CACHE_DIR.rglob("*") if f.is_file())
    n_images = sum(1 for v in _media_index.values() if v["type"] == "image")
    n_videos = sum(1 for v in _media_index.values() if v["type"] == "video")
    return {
        "cdn_cached_files": total_cached,
        "cdn_cache_mb": round(cache_size / 1024 / 1024, 2),
        "local_images": n_images,
        "local_videos": n_videos,
        "keys_loaded": _aes_key is not None,
    }
