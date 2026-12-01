"""查找微信本地朋友圈图片缓存"""
import sys, os, re, sqlite3
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')

print(f'=== WeChat data dir: {wx_data} ===')
print(f'Exists: {wx_data.exists()}')

# 1. Check resource directory (common location for cached media)
resource_dir = wx_data / 'resource'
if resource_dir.exists():
    print(f'\n=== resource/ ===')
    for item in sorted(resource_dir.iterdir()):
        if item.is_dir():
            count = sum(1 for _ in item.rglob('*') if _.is_file())
            size = sum(f.stat().st_size for f in item.rglob('*') if f.is_file())
            print(f'  {item.name}/ -> {count} files, {size/1024/1024:.1f} MB')
        else:
            print(f'  {item.name} ({item.stat().st_size} bytes)')

# 2. Check msg directory
msg_dir = wx_data / 'msg'
if msg_dir.exists():
    print(f'\n=== msg/ ===')
    for item in sorted(msg_dir.iterdir()):
        if item.is_dir():
            count = sum(1 for _ in item.rglob('*') if _.is_file())
            size = sum(f.stat().st_size for f in item.rglob('*') if f.is_file())
            print(f'  {item.name}/ -> {count} files, {size/1024/1024:.1f} MB')

# 3. Check cache directory
cache_dir = wx_data / 'cache'
if cache_dir.exists():
    print(f'\n=== cache/ ===')
    for item in sorted(cache_dir.iterdir()):
        if item.is_dir():
            count = sum(1 for _ in item.rglob('*') if _.is_file())
            size = sum(f.stat().st_size for f in item.rglob('*') if f.is_file())
            print(f'  {item.name}/ -> {count} files, {size/1024/1024:.1f} MB')

# 4. Search for SNS-related files/dirs
print(f'\n=== Searching for SNS/Moments related files ===')
for pattern in ['*sns*', '*SNS*', '*moment*', '*timeline*', '*feed*']:
    matches = list(wx_data.rglob(pattern))
    if matches:
        for m in matches[:10]:
            if m.is_file():
                print(f'  FILE: {m.relative_to(wx_data)} ({m.stat().st_size} bytes)')
            else:
                count = sum(1 for _ in m.rglob('*') if _.is_file())
                print(f'  DIR:  {m.relative_to(wx_data)}/ ({count} files)')

# 5. Check hardlink.db for image path mappings
print(f'\n=== hardlink.db analysis ===')
hardlink_db = wx_data / 'db_storage' / 'hardlink' / 'hardlink.db'
if hardlink_db.exists():
    conn = sqlite3.connect(str(hardlink_db))
    cur = conn.cursor()
    tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(f'Tables: {[t[0] for t in tables]}')
    for t in tables[:5]:
        cols = cur.execute(f'PRAGMA table_info("{t[0]}")').fetchall()
        count = cur.execute(f'SELECT COUNT(*) FROM "{t[0]}"').fetchone()[0]
        print(f'\n  {t[0]} ({count} rows): {[c[1] for c in cols]}')
        rows = cur.execute(f'SELECT * FROM "{t[0]}" LIMIT 3').fetchall()
        for r in rows:
            print(f'    {str(r)[:200]}')
    conn.close()

# 6. Check message_resource.db for media references
print(f'\n=== message_resource.db ===')
res_db = wx_data / 'db_storage' / 'message' / 'message_resource.db'
if res_db.exists():
    conn = sqlite3.connect(str(res_db))
    cur = conn.cursor()
    tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(f'Tables: {[t[0] for t in tables]}')
    for t in tables[:3]:
        cols = cur.execute(f'PRAGMA table_info("{t[0]}")').fetchall()
        count = cur.execute(f'SELECT COUNT(*) FROM "{t[0]}"').fetchone()[0]
        print(f'  {t[0]} ({count} rows): {[c[1] for c in cols][:8]}')
        rows = cur.execute(f'SELECT * FROM "{t[0]}" LIMIT 2').fetchall()
        for r in rows:
            vals = []
            for v in r:
                if isinstance(v, bytes):
                    vals.append(f'<bytes:{len(v)}>')
                elif isinstance(v, str) and len(v) > 80:
                    vals.append(v[:80]+'...')
                else:
                    vals.append(str(v))
            print(f'    {", ".join(vals)[:200]}')
    conn.close()

# 7. Look for actual image files in resource dir
print(f'\n=== Sample image files in resource/ ===')
if resource_dir.exists():
    img_files = list(resource_dir.rglob('*'))[:20]
    for f in img_files:
        if f.is_file() and f.stat().st_size > 1000:
            # Check if it's an image
            with open(f, 'rb') as fh:
                header = fh.read(8)
            is_img = header[:2] == b'\xff\xd8' or header[:4] == b'\x89PNG' or header[:4] == b'GIF8'
            if is_img:
                print(f'  {f.relative_to(wx_data)} ({f.stat().st_size} bytes, hex={header[:4].hex()})')
