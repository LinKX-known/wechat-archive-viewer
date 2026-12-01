"""从 git 历史 + 当前缓存 提取所有朋友圈图片, 去重后导出"""
import sys, os, subprocess, hashlib, shutil
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

REPO = r"C:\Users\c1135\Desktop\WECHAT"
OUT = Path(r"C:\Users\c1135\Desktop\恢复的图片")
CACHE = Path(REPO) / "backend" / "image_cache"

OUT.mkdir(parents=True, exist_ok=True)

def sniff_ext(b: bytes) -> str:
    if b[:3] == b'\xff\xd8\xff':
        return '.jpg'
    if b[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if b[:6] in (b'GIF87a', b'GIF89a'):
        return '.gif'
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        return '.webp'
    if b[:4] == b'\x1a\x45\xdf\xa3':
        return '.webm'
    if b[4:8] == b'ftyp':
        return '.mp4'
    return ''

def run(args):
    r = subprocess.run(args, capture_output=True, cwd=REPO)
    return r.stdout

print("=" * 70)
print("从 git 历史提取所有 image_cache 图片")
print("=" * 70)

# 1. 列出所有 image_cache 相关的 blob
raw = run(['git', 'rev-list', '--objects', '--all'])
objs = {}
for line in raw.decode('utf-8', errors='replace').split('\n'):
    line = line.strip()
    if not line:
        continue
    parts = line.split(' ', 1)
    if len(parts) != 2:
        continue
    sha, path = parts
    if 'image_cache' in path:
        objs[sha] = path

print(f"git 中找到 {len(objs)} 个 image_cache 对象")

saved = 0
skipped = 0
seen_hashes = set()
manifest = []

for i, (sha, path) in enumerate(objs.items(), 1):
    try:
        blob = run(['git', 'cat-file', 'blob', sha])
    except Exception:
        skipped += 1
        continue
    if not blob or len(blob) < 200:
        skipped += 1
        continue
    ext = sniff_ext(blob)
    if not ext:
        skipped += 1
        continue
    h = hashlib.sha256(blob).hexdigest()[:16]
    if h in seen_hashes:
        continue
    seen_hashes.add(h)
    name = f"git_{h}{ext}"
    fp = OUT / name
    if not fp.exists():
        fp.write_bytes(blob)
    saved += 1
    manifest.append((name, len(blob), path))
    if i % 200 == 0:
        print(f"  已处理 {i}/{len(objs)} ...")

print(f"git 图片导出: {saved} 张 (跳过 {skipped})")

# 2. 当前缓存
print("\n处理当前 image_cache ...")
cur_saved = 0
if CACHE.exists():
    for f in CACHE.rglob('*'):
        if not f.is_file():
            continue
        try:
            b = f.read_bytes()
        except Exception:
            continue
        ext = sniff_ext(b)
        if not ext:
            continue
        h = hashlib.sha256(b).hexdigest()[:16]
        if h in seen_hashes:
            continue
        seen_hashes.add(h)
        name = f"cache_{h}{ext}"
        (OUT / name).write_bytes(b)
        cur_saved += 1
        manifest.append((name, len(b), str(f)))
print(f"当前缓存导出: {cur_saved} 张")

# 3. 汇总
total = saved + cur_saved
total_size = sum(f.stat().st_size for f in OUT.iterdir() if f.is_file())
print("\n" + "=" * 70)
print(f"共恢复 {total} 张图片, {total_size/1024/1024:.1f} MB")
print(f"目录: {OUT}")
print("=" * 70)

# 按格式统计
from collections import Counter
fmt = Counter(f.suffix for f in OUT.iterdir() if f.is_file())
print("\n格式分布:")
for k, v in fmt.most_common():
    print(f"  {k or '(无扩展名)'}: {v}")

# 写清单
import json
(OUT / "_清单.json").write_text(
    json.dumps([{'file': n, 'size': s, 'src': p} for n, s, p in manifest],
               ensure_ascii=False, indent=1), encoding='utf-8')
print(f"\n清单: {OUT / '_清单.json'}")
