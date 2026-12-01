"""
朋友圈媒体代理服务

策略（按优先级）：
1. 本地缓存（已解密的文件直接返回）
2. CDN 下载 + ISAAC-64 解密（需要 url + token + key）
3. 本地 V2 缓存解密（cache/*/Sns/Img/ 下的加密文件）
"""
import gzip
import hashlib
import io
import json
import os
import re
import select
import struct
import subprocess
import threading
import urllib.request
import ssl
from pathlib import Path
from typing import Optional

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

_this_file = Path(__file__).resolve()
PROJECT_ROOT = _this_file.parent.parent.parent
CACHE_DIR = PROJECT_ROOT / "image_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

WX_DATA_DIR = Path(os.getenv(
    "WX_DATA_DIR",
    r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5"
))

KEYS_FILE = PROJECT_ROOT / "image_keys.json"

# ─── V2 本地缓存解密 ─────────────────────────────────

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
            KEYS_FILE.write_text(json.dumps({"aes_key": str(result[0]), "xor_key": int(result[1])}))
    except Exception:
        pass


def _decrypt_v2_local(data: bytes) -> Optional[bytes]:
    """Decrypt V2 format local cache file"""
    _load_keys()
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


# ─── ISAAC-64 CDN 解密（通过 WeFlow WASM） ──────────

_ctx = ssl.create_default_context()
_ctx.check_hostname = False
_ctx.verify_mode = ssl.CERT_NONE

_NATIVE_DIR = _this_file.parent / "native"
_HELPER_JS = _NATIVE_DIR / "weflow_wasm_keystream.js"


def _wasm_keystream(key: str, size: int) -> bytes:
    """Generate ISAAC-64 keystream using WeFlow's WASM via Node.js CLI"""
    import base64

    if not _HELPER_JS.exists():
        raise RuntimeError(f"WASM helper not found: {_HELPER_JS}")

    # Use CLI mode (simpler, no stdio pipe issues on Windows)
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    result = subprocess.run(
        ["node", str(_HELPER_JS), str(key), str(size)],
        capture_output=True, timeout=30,
        creationflags=creationflags,
    )
    if result.returncode != 0:
        raise RuntimeError(f"WASM failed: {result.stderr.decode()[:200]}")
    return base64.b64decode(result.stdout.strip())


def _fix_cdn_url(url: str, token: str, is_video: bool = False) -> str:
    """Fix CDN URL: unescape XML entities, http→https, /150→/0, append token if not already present"""
    import html as html_mod
    fixed = html_mod.unescape(url).replace('http://', 'https://')
    if not is_video:
        fixed = re.sub(r'/150($|\?)', r'/0\1', fixed)
    # Only append token if not already in URL
    if token and 'token=' not in fixed:
        sep = '&' if '?' in fixed else '?'
        if is_video:
            base = fixed.split('?')[0]
            existing = fixed.split('?')[1] if '?' in fixed else ''
            fixed = f"{base}?token={token}&idx=1"
            if existing:
                fixed = f"{fixed}&{existing}"
        else:
            fixed = f"{fixed}{sep}token={token}&idx=1"
    return fixed


def _download_and_decrypt_cdn(url: str, token: str, key: int, is_video: bool = False) -> Optional[bytes]:
    """Download from CDN and decrypt with ISAAC-64 (WASM)"""
    fixed_url = _fix_cdn_url(url, token, is_video)

    headers = {
        'User-Agent': 'MicroMessenger Client',
        'Accept': '*/*',
        'Connection': 'keep-alive',
    }
    if not is_video:
        headers['Accept-Encoding'] = 'gzip, deflate, br'

    try:
        req = urllib.request.Request(fixed_url, headers=headers)
        resp = urllib.request.urlopen(req, timeout=15, context=_ctx)
        data = resp.read()

        # Handle gzip
        if data[:2] == b'\x1f\x8b':
            try:
                data = gzip.decompress(data)
            except Exception:
                pass

        # Check if already valid image (no decryption needed)
        if not is_video:
            if data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n':
                return data
        else:
            if len(data) > 8 and data[4:8] == b'ftyp':
                return data

        # Decrypt with ISAAC-64 via WASM
        x_enc = resp.headers.get('x-Enc', resp.headers.get('x-enc', '0'))
        if key > 0 and (x_enc == '1' or (not is_video and data[:3] != b'\xff\xd8\xff')):
            try:
                ks = _wasm_keystream(str(key), len(data) if not is_video else min(131072, len(data)))
                if is_video:
                    result = bytearray(data)
                    n = min(len(ks), len(result))
                    for i in range(n):
                        result[i] ^= ks[i]
                    data = bytes(result)
                else:
                    data = bytes(a ^ b for a, b in zip(data, ks))
            except Exception as e:
                print(f"[image_proxy] WASM decrypt failed: {e}")
                return None

        # Validate
        if is_video:
            if len(data) > 8 and data[4:8] == b'ftyp':
                return data
        else:
            if data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n':
                return data
            if data[:4] == b'RIFF' and len(data) > 12 and data[8:12] == b'WEBP':
                return data

        # Return anyway if reasonably sized
        if len(data) > 1000:
            return data
        return None
    except Exception:
        return None


# ─── 本地缓存索引 ────────────────────────────────────

_media_index: dict = {}  # local_id -> {path, type, width, height, size, data}


def get_media_by_id(local_id: str) -> Optional[dict]:
    return _media_index.get(local_id)


def get_all_media(media_type: str = "image") -> list[dict]:
    return [{"local_id": lid, "type": info["type"], "width": info["width"],
             "height": info["height"], "size": info["size"]}
            for lid, info in _media_index.items() if info["type"] == media_type]


# ─── 持久缓存 ────────────────────────────────────────

def _cache_path(key_str: str) -> Path:
    h = hashlib.md5(key_str.encode()).hexdigest()
    return CACHE_DIR / h[:2] / h


# ─── 主入口 ──────────────────────────────────────────

def fetch_image(url: str = "", local_id: str = "",
                token: str = "", key: int = 0,
                is_video: bool = False, **kwargs) -> Optional[bytes]:
    """
    Fetch image/video with multiple strategies:
    1. Local ID (pre-decrypted)
    2. Persistent cache
    3. CDN download + ISAAC-64 decrypt
    """
    # 1. Local ID
    if local_id:
        info = _media_index.get(local_id)
        if info and info.get("data"):
            return info["data"]

    # 2. Persistent cache
    cache_key = f"{url}|{token}|{key}"
    cache_file = _cache_path(cache_key)
    if cache_file.exists() and cache_file.stat().st_size > 100:
        return cache_file.read_bytes()

    # 3. CDN download + decrypt
    if url and token and key:
        data = _download_and_decrypt_cdn(url, token, key, is_video)
        if data:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_bytes(data)
            return data

    # 4. Try CDN without decrypt (some images aren't encrypted)
    if url:
        try:
            fixed = url.replace('http://', 'https://')
            if token:
                sep = '&' if '?' in fixed else '?'
                fixed = f"{fixed}{sep}token={token}&idx=1"
            req = urllib.request.Request(fixed, headers={
                'User-Agent': 'MicroMessenger Client', 'Accept': '*/*',
            })
            resp = urllib.request.urlopen(req, timeout=10, context=_ctx)
            data = resp.read()
            if data[:2] == b'\xff\xd8' or data[:4] == b'\x89PNG':
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_bytes(data)
                return data
        except Exception:
            pass

    return None


def get_cache_stats() -> dict:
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
