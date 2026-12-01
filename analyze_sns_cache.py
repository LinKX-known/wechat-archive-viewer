"""分析微信朋友圈本地图片缓存结构"""
import sys, os, re
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')

# 1. List all Sns cache directories
print('=== SNS Cache Directories ===')
for month_dir in sorted(wx_data.glob('cache/*/Sns')):
    files = list(month_dir.rglob('*'))
    img_files = [f for f in files if f.is_file()]
    total_size = sum(f.stat().st_size for f in img_files)
    print(f'  {month_dir.relative_to(wx_data)}/ -> {len(img_files)} files, {total_size/1024/1024:.1f} MB')

    # Show subdirectory structure
    for sub in sorted(month_dir.iterdir()):
        if sub.is_dir():
            sub_files = list(sub.rglob('*'))
            sub_imgs = [f for f in sub_files if f.is_file()]
            print(f'    {sub.name}/ -> {len(sub_imgs)} files')
            # Show sample files
            for f in sub_imgs[:5]:
                with open(f, 'rb') as fh:
                    header = fh.read(8)
                is_jpg = header[:2] == b'\xff\xd8'
                is_png = header[:4] == b'\x89PNG'
                fmt = 'JPEG' if is_jpg else ('PNG' if is_png else f'unknown({header[:4].hex()})')
                print(f'      {f.relative_to(month_dir)} ({f.stat().st_size} bytes, {fmt})')

# 2. Check business/sns directory
print('\n=== business/sns/ ===')
biz_sns = wx_data / 'business' / 'sns'
if biz_sns.exists():
    for item in sorted(biz_sns.iterdir()):
        if item.is_file():
            with open(item, 'rb') as fh:
                header = fh.read(8)
            is_jpg = header[:2] == b'\xff\xd8'
            is_png = header[:4] == b'\x89PNG'
            fmt = 'JPEG' if is_jpg else ('PNG' if is_png else f'other({header[:4].hex()})')
            print(f'  {item.name} ({item.stat().st_size} bytes, {fmt})')
        elif item.is_dir():
            count = sum(1 for _ in item.rglob('*') if _.is_file())
            print(f'  {item.name}/ ({count} files)')

# 3. Try to match CDN URL paths to local cache filenames
print('\n=== Matching CDN URLs to local files ===')
# The CDN URL path like: Nc8GqqLMAIicos1H1W6kJqbUicVf8oOyW4ZDPLbYIrlBowwxGmhnqXGN7VV1XW9rHlsrNZ2t1fUBw
# might correspond to a local filename

# Get a few CDN paths from sns.db
import sqlite3
conn = sqlite3.connect(str(wx_data / 'db_storage' / 'sns' / 'sns.db'))
cur = conn.cursor()
rows = cur.execute("""
    SELECT content FROM SnsTimeLine
    WHERE content LIKE '%qpic.cn%'
    ORDER BY tid DESC LIMIT 5
""").fetchall()
conn.close()

cdn_paths = set()
for (content,) in rows:
    # Extract the path part of qpic URLs
    matches = re.findall(r'qpic\.cn/mmsns/([A-Za-z0-9_-]+)', content)
    cdn_paths.update(matches)

print(f'Unique CDN path tokens: {len(cdn_paths)}')
for p in list(cdn_paths)[:5]:
    print(f'  CDN: {p}')
    # Search for this token in local cache filenames
    found = False
    for cache_dir in wx_data.glob('cache/*/Sns'):
        for f in cache_dir.rglob('*'):
            if f.is_file() and p[:20] in f.name:
                print(f'    -> FOUND: {f.relative_to(wx_data)} ({f.stat().st_size} bytes)')
                found = True
                break
        if found:
            break
    if not found:
        # Also try partial match
        for cache_dir in wx_data.glob('cache/*/Sns'):
            for f in cache_dir.rglob(f'*{p[:10]}*'):
                if f.is_file():
                    print(f'    -> PARTIAL: {f.relative_to(wx_data)} ({f.stat().st_size} bytes)')
                    found = True
                    break
            if found:
                break
    if not found:
        print(f'    -> NOT FOUND locally')

# 4. List ALL files in Sns cache with their names to understand naming pattern
print('\n=== All SNS cache file names (sample) ===')
for cache_dir in sorted(wx_data.glob('cache/*/Sns')):
    print(f'\n  {cache_dir.relative_to(wx_data)}/')
    all_files = sorted(cache_dir.rglob('*'))
    for f in all_files[:30]:
        if f.is_file():
            print(f'    {f.relative_to(cache_dir)} ({f.stat().st_size} bytes)')
