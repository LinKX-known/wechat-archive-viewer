"""彻底搜索微信数据目录，找到朋友圈帖子→本地缓存文件的映射关系"""
import sys, os, re, sqlite3, struct, hashlib, json
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

wx_data = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5")
decrypted = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")

# ============================================================
# 策略1: 检查 sns.db 的 pack_info_buf 字段（可能是 protobuf 包含映射信息）
# ============================================================
print("=" * 60)
print("策略1: sns.db pack_info_buf 分析")
print("=" * 60)

conn = sqlite3.connect(str(decrypted / "sns" / "sns.db"))
conn.text_factory = bytes
cur = conn.cursor()

# 找一条有图片的帖子，看 pack_info_buf
rows = cur.execute("""
    SELECT tid, user_name, content, pack_info_buf FROM SnsTimeLine
    WHERE content LIKE '%qpic.cn%' AND content LIKE '%<size%'
    ORDER BY tid DESC LIMIT 5
""").fetchall()

for tid, uname, content, pib in rows:
    # Decode bytes to str where needed
    if isinstance(content, bytes):
        content = content.decode('utf-8', errors='replace')
    if isinstance(uname, bytes):
        uname = uname.decode('utf-8', errors='replace')
    # Extract first image URL path token
    url_match = re.search(r'mmsns/([A-Za-z0-9_-]+)', content)
    cdn_token = url_match.group(1)[:30] if url_match else '?'

    # Extract size info
    size_match = re.search(r'<size\s+width="(\d+)"\s+height="(\d+)"', content)
    dims = f'{size_match.group(1)}x{size_match.group(2)}' if size_match else '?x?'

    print(f'\ntid={tid} user={uname} dims={dims} cdn={cdn_token}...')

    if pib:
        if isinstance(pib, bytes):
            print(f'  pack_info_buf: {len(pib)} bytes, hex={pib[:60].hex()}')
            # Try to find any recognizable strings or hashes in it
            # Look for 30-char hex strings (local cache filename pattern)
            hex_strings = re.findall(b'[0-9a-f]{20,}', pib)
            if hex_strings:
                for hs in hex_strings[:5]:
                    print(f'    hex string: {hs.decode()}')
            # Look for any ASCII strings
            ascii_strings = re.findall(b'[\x20-\x7e]{4,}', pib)
            if ascii_strings:
                for s in ascii_strings[:5]:
                    print(f'    ascii: {s.decode()}')
        else:
            print(f'  pack_info_buf: {str(pib)[:200]}')
    else:
        print(f'  pack_info_buf: None')

conn.close()

# ============================================================
# 策略2: 检查 business/sns 目录（可能有索引文件）
# ============================================================
print("\n" + "=" * 60)
print("策略2: business/sns 目录深入分析")
print("=" * 60)

biz_sns = wx_data / "business" / "sns"
if biz_sns.exists():
    for item in sorted(biz_sns.rglob("*")):
        if item.is_file():
            data = item.read_bytes()
            print(f'\n  {item.relative_to(wx_data)} ({len(data)} bytes)')
            print(f'    hex: {data[:40].hex()}')
            # Check if it contains any recognizable patterns
            if b'Sns' in data or b'sns' in data or b'timeline' in data.lower():
                print(f'    Contains SNS-related strings!')
            # Try to decode as text
            try:
                text = data.decode('utf-8', errors='replace')
                if any(c.isalpha() for c in text[:100]):
                    printable = ''.join(c if c.isprintable() else '.' for c in text[:200])
                    print(f'    text: {printable}')
            except:
                pass

# ============================================================
# 策略3: 检查 cache 目录下是否有索引/数据库文件
# ============================================================
print("\n" + "=" * 60)
print("策略3: cache 目录下的非图片文件")
print("=" * 60)

for month_dir in sorted(wx_data.glob("cache/*/Sns")):
    for f in sorted(month_dir.rglob("*")):
        if f.is_file() and f.parent.name not in ("Img", "Video", "Temp"):
            print(f'  {f.relative_to(wx_data)} ({f.stat().st_size} bytes)')
        elif f.is_file() and f.suffix not in ('',) and f.parent.name in ("Img", "Video"):
            # Non-standard files in Img/Video dirs
            print(f'  {f.relative_to(wx_data)} ({f.stat().st_size} bytes) [non-standard]')

# Also check for any .db, .json, .idx, .index files anywhere in cache
for f in wx_data.glob("cache/**/*"):
    if f.is_file() and f.suffix in ('.db', '.json', '.idx', '.index', '.sqlite', '.dat'):
        print(f'  INDEX FILE: {f.relative_to(wx_data)} ({f.stat().st_size} bytes)')

# ============================================================
# 策略4: 检查 SnsTopItem_1 表（可能有映射信息）
# ============================================================
print("\n" + "=" * 60)
print("策略4: SnsTopItem_1 表分析")
print("=" * 60)

conn = sqlite3.connect(str(decrypted / "sns" / "sns.db"))
conn.text_factory = bytes
cur = conn.cursor()
rows = cur.execute("SELECT * FROM SnsTopItem_1 ORDER BY create_time DESC LIMIT 5").fetchall()
cols = [d[0] for d in cur.description]
print(f'Columns: {cols}')
for r in rows:
    d = {}
    for i, c in enumerate(cols):
        v = r[i]
        if isinstance(v, str) and len(v) > 80:
            v = v[:80] + '...'
        d[c] = v
    print(f'  {json.dumps(d, ensure_ascii=False, default=str)[:300]}')
conn.close()

# ============================================================
# 策略5: 暴力匹配 - 解密所有本地缓存图片，计算内容hash，
#         然后从CDN下载一张已知图片解密后对比hash
# ============================================================
print("\n" + "=" * 60)
print("策略5: 内容hash暴力匹配测试")
print("=" * 60)

# 先拿一条有图片的朋友圈
conn = sqlite3.connect(str(decrypted / "sns" / "sns.db"))
conn.text_factory = bytes
cur = conn.cursor()
row = cur.execute("""
    SELECT tid, content FROM SnsTimeLine
    WHERE content LIKE '%qpic.cn%' AND content LIKE '%<size width="1038"%'
    ORDER BY tid DESC LIMIT 1
""").fetchone()
conn.close()

if row:
    tid, content = row
    if isinstance(content, bytes):
        content = content.decode('utf-8', errors='replace')
    url_match = re.search(r'<url[^>]*>(https?://[^<]+)</url>', content)
    token_match = re.search(r'token="([^"]*)"', content)
    key_match = re.search(r'<url[^>]*key="([^"]*)"', content)
    size_match = re.search(r'<size\s+width="(\d+)"\s+height="(\d+)"\s+totalSize="(\d+)"', content)

    if url_match and token_match and key_match:
        url = url_match.group(1)
        token = token_match.group(1)
        key = int(key_match.group(1))
        total_size = int(size_match.group(3)) if size_match else 0
        width = int(size_match.group(1)) if size_match else 0
        height = int(size_match.group(2)) if size_match else 0

        print(f'Target: tid={tid} {width}x{height} totalSize={total_size}')
        print(f'URL: {url[:60]}...')
        print(f'Key: {key}, Token: {token[:20]}...')

        # Download and decrypt from CDN
        import urllib.request, ssl, gzip, subprocess, base64
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        fixed = url.replace('http://', 'https://')
        fixed = re.sub(r'/150($|\?)', r'/0\1', fixed)
        sep = '&' if '?' in fixed else '?'
        fixed = f'{fixed}{sep}token={token}&idx=1'

        try:
            req = urllib.request.Request(fixed, headers={
                'User-Agent': 'MicroMessenger Client',
                'Accept': '*/*',
                'Accept-Encoding': 'gzip, deflate, br',
            })
            resp = urllib.request.urlopen(req, timeout=15, context=ctx)
            raw = resp.read()
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)

            # Decrypt with WASM
            helper = r"C:\Users\c1135\Desktop\WECHAT\backend\app\services\native\weflow_wasm_keystream.js"
            result = subprocess.run(
                ["node", helper, str(key), str(len(raw))],
                capture_output=True, timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            ks = base64.b64decode(result.stdout.strip())
            decrypted_img = bytes(a ^ b for a, b in zip(raw, ks))

            cdn_hash = hashlib.md5(decrypted_img).hexdigest()
            cdn_size = len(decrypted_img)
            print(f'CDN decrypted: {cdn_size} bytes, md5={cdn_hash}')
            print(f'  First 8 hex: {decrypted_img[:8].hex()}')

            # Now search ALL local cache files for matching content
            print(f'\nSearching {1779} local cache files for match...')

            # Load V2 decrypt keys
            keys_file = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\image_keys.json")
            keys_data = json.loads(keys_file.read_text())
            aes_key = keys_data['aes_key'].encode()
            xor_key = keys_data['xor_key']

            from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

            V2_MAGIC = b"\x07\x08\x56\x32\x08\x07"
            found = False

            for month_dir in sorted(wx_data.glob("cache/*/Sns/Img")):
                for f in sorted(month_dir.rglob("*")):
                    if not f.is_file() or f.stat().st_size < 100:
                        continue
                    data = f.read_bytes()
                    if len(data) < 31 or data[:6] != V2_MAGIC:
                        continue

                    aes_size, xor_size = struct.unpack_from("<LL", data, 6)
                    aes_blk = aes_size + (16 - aes_size % 16) if aes_size % 16 else aes_size + 16
                    off = 15
                    try:
                        dec = Cipher(algorithms.AES(aes_key), modes.ECB()).decryptor()
                        pt = dec.update(data[off:off+aes_blk]) + dec.finalize()
                        pad = pt[-1] if pt else 0
                        if 1 <= pad <= 16 and all(b == pad for b in pt[-pad:]):
                            pt = pt[:-pad]
                        off += aes_blk
                        raw_part = data[off:len(data)-xor_size]
                        xored = bytes(b ^ (xor_key & 0xFF) for b in data[len(data)-xor_size:])
                        out = pt + raw_part + xored
                        # Trim footer
                        if out[:2] == b'\xff\xd8':
                            idx = out.rfind(b'\xff\xd9')
                            if 0 < idx < len(out) - 2:
                                out = out[:idx+2]

                        local_hash = hashlib.md5(out).hexdigest()
                        local_size = len(out)

                        # Check exact match
                        if local_hash == cdn_hash:
                            print(f'\n  *** EXACT MATCH ***')
                            print(f'  Local: {f.relative_to(wx_data)}')
                            print(f'  Size: {local_size} vs CDN {cdn_size}')
                            print(f'  MD5: {local_hash}')
                            found = True
                            break

                        # Check size match (within 5%)
                        if abs(local_size - cdn_size) < max(100, cdn_size * 0.05):
                            print(f'  SIZE MATCH: {f.name} local={local_size} cdn={cdn_size} diff={abs(local_size-cdn_size)}')

                    except Exception:
                        continue

                if found:
                    break

            if not found:
                print(f'\n  No exact match found in local cache.')
                print(f'  This means the image was NOT cached locally.')
                print(f'  CDN download + ISAAC-64 decrypt is the ONLY way to get it.')

        except Exception as e:
            print(f'CDN download failed: {e}')
