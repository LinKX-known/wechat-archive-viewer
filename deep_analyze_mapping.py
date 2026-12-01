"""深入分析：找到 CDN URL 到本地缓存文件的可靠映射方式"""
import sys, os, re, struct, hashlib, io, sqlite3
from pathlib import Path
from Crypto.Cipher import AES as PyAES
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from PIL import Image

sys.stdout.reconfigure(encoding='utf-8')

wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')
decrypted_sns = Path(r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db')

AES_KEY = b'055a4e970895d309'
XOR_KEY = 194
V2_MAGIC = b"\x07\x08\x56\x32\x08\x07"

def decrypt_v2(data):
    if len(data) < 31 or data[:6] != V2_MAGIC:
        return None
    try:
        aes_size, xor_size = struct.unpack_from("<LL", data, 6)
        aes_blk = aes_size + (16 - aes_size % 16) if aes_size % 16 else aes_size + 16
        off = 15
        aes_data = data[off:off + aes_blk]
        off += aes_blk
        raw_data = data[off:len(data) - xor_size]
        xor_data = data[len(data) - xor_size:]
        dec = Cipher(algorithms.AES(AES_KEY), modes.ECB()).decryptor()
        pt = dec.update(aes_data) + dec.finalize()
        pad = pt[-1] if pt else 0
        if 1 <= pad <= 16 and all(b == pad for b in pt[-pad:]):
            pt = pt[:-pad]
        out = pt + raw_data + bytes(b ^ (XOR_KEY & 0xFF) for b in xor_data)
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
    except:
        return None

# Step 1: Build complete local cache index with MD5 of decrypted content
print("=== Step 1: Building local cache index with content MD5 ===")
local_index = {}  # md5_of_decrypted -> (path, width, height, size)
local_by_dims = {}  # (w,h) -> [(md5, path, size)]

count = 0
for month_dir in sorted(wx_data.glob("cache/*/Sns/Img")):
    for f in sorted(month_dir.rglob("*")):
        if not f.is_file() or f.stat().st_size < 100:
            continue
        data = f.read_bytes()
        decrypted = decrypt_v2(data)
        if not decrypted or len(decrypted) < 100:
            continue
        content_md5 = hashlib.md5(decrypted).hexdigest()
        try:
            img = Image.open(io.BytesIO(decrypted))
            w, h = img.size
        except:
            w, h = 0, 0
        plain_size = len(decrypted)
        local_index[content_md5] = (str(f), w, h, plain_size)
        local_by_dims.setdefault((w, h), []).append((content_md5, str(f), plain_size))
        count += 1

print(f"Indexed {count} local images")
print(f"Unique dimensions: {len(local_by_dims)}")

# Step 2: Get朋友圈 posts with images from decrypted sns.db
print("\n=== Step 2: Analyzing朋友圈 XML for mapping clues ===")
conn = sqlite3.connect(str(decrypted_sns))
cur = conn.cursor()

# Get posts with images that have both CDN URLs and size info
rows = cur.execute("""
    SELECT tid, user_name, content FROM SnsTimeLine
    WHERE content LIKE '%qpic.cn%' AND content LIKE '%<size%'
    ORDER BY tid DESC LIMIT 20
""").fetchall()

matched = 0
unmatched = 0

for tid, uname, content in rows:
    # Extract all media blocks
    media_blocks = re.findall(r'<media>([\s\S]*?)</media>', content)

    for block in media_blocks:
        # Get CDN URL
        url_m = re.search(r'<url[^>]*>(https?://[^<]+)</url>', block)
        if not url_m:
            continue
        cdn_url = url_m.group(1)

        # Get MD5 from URL attributes
        md5_m = re.search(r'md5="([^"]*)"', url_m.group(0).split('>')[0] + '>')
        # Actually get from the full url tag
        url_tag = re.search(r'<url([^>]*)>', block)
        md5_attr = None
        if url_tag:
            md5_m2 = re.search(r'md5="([^"]*)"', url_tag.group(1))
            if md5_m2:
                md5_attr = md5_m2.group(1)

        # Get size info
        size_m = re.search(r'<size\s+width="(\d+)"\s+height="(\d+)"\s+totalSize="(\d+)"', block)
        if not size_m:
            size_m = re.search(r'<size[^>]*width="(\d+)"[^>]*height="(\d+)"', block)

        width = int(size_m.group(1)) if size_m else 0
        height = int(size_m.group(2)) if size_m else 0
        total_size = int(size_m.group(3)) if size_m and len(size_m.groups()) >= 3 else 0

        # Get media ID
        id_m = re.search(r'<id>(\d+)</id>', block)
        media_id = id_m.group(1) if id_m else '?'

        # Try to find matching local file
        # Method 1: Check if MD5 attribute matches any local file's content MD5
        found_by_md5 = False
        if md5_attr and md5_attr in local_index:
            path, w, h, s = local_index[md5_attr]
            print(f"  ✅ MD5 MATCH: {md5_attr} -> {Path(path).name} ({w}x{h}, {s}b)")
            matched += 1
            found_by_md5 = True
            continue

        # Method 2: Check dims match
        dims_candidates = local_by_dims.get((width, height), [])

        # Method 3: Check if MD5 of CDN URL path matches
        cdn_path_m = re.search(r'mmsns/([A-Za-z0-9_-]+)', cdn_url)
        cdn_token = cdn_path_m.group(1) if cdn_path_m else ''
        cdn_token_md5 = hashlib.md5(cdn_token.encode()).hexdigest() if cdn_token else ''

        # Method 4: Check various hash combinations
        found = False
        for hash_val, label in [
            (md5_attr, "xml_md5_attr"),
            (cdn_token_md5, "cdn_token_md5"),
            (hashlib.md5(cdn_url.encode()).hexdigest(), "full_url_md5"),
        ]:
            if hash_val and hash_val in local_index:
                path, w, h, s = local_index[hash_val]
                print(f"  ✅ {label} MATCH: {hash_val[:16]}... -> {Path(path).name}")
                matched += 1
                found = True
                break
            # Try first 30 chars
            if hash_val and len(hash_val) >= 30:
                h30 = hash_val[:30]
                # Check against local filenames directly
                for local_name in os.listdir(wx_data / 'cache' / '2026-11' / 'Sns' / 'Img' / hash_val[:2]) if (wx_data / 'cache' / '2026-11' / 'Sns' / 'Img' / hash_val[:2]).exists() else []:
                    if local_name == h30:
                        print(f"  ✅ filename MATCH: {h30}")
                        matched += 1
                        found = True
                        break
            if found:
                break

        if not found:
            unmatched += 1
            if unmatched <= 5:
                n_cands = len(dims_candidates)
                print(f"  ❌ NO MATCH: md5={md5_attr}, dims={width}x{height}, totalSize={total_size}, candidates_with_dims={n_cands}, media_id={media_id}")
                # Show what dims candidates look like
                if dims_candidates:
                    for cmd5, cpath, csize in dims_candidates[:3]:
                        print(f"      dim_candidate: {Path(cpath).name} size={csize} content_md5={cmd5[:16]}")

conn.close()

print(f"\n=== Results: {matched} matched, {unmatched} unmatched ===")

# Step 3: Check if there's a pattern we're missing
print("\n=== Step 3: Checking business/sns directory ===")
biz_sns = wx_data / 'business' / 'sns'
if biz_sns.exists():
    for item in sorted(biz_sns.rglob('*')):
        if item.is_file():
            print(f"  {item.relative_to(wx_data)} ({item.stat().st_size} bytes)")
            if item.stat().st_size < 5000 and item.suffix not in ('.crc',):
                try:
                    content = item.read_text(errors='replace')[:300]
                    if content.strip():
                        print(f"    Content: {content[:200]}")
                except:
                    pass
