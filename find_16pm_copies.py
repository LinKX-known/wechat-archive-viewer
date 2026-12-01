"""查找 15:00~17:30 之间生成的文件, 找可能的旧朋友圈副本"""
import sys, os
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

# 今天 15:00 ~ 17:40 的时间戳
def ts(h, m):
    d = datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)
    return d.timestamp()

lo, hi = ts(14, 30), ts(17, 40)
print(f"时间窗: {datetime.fromtimestamp(lo):%H:%M} ~ {datetime.fromtimestamp(hi):%H:%M}")

roots = [
    r"C:\Users\c1135\AppData\Local\Temp",
    r"C:\Users\c1135\Desktop",
    r"C:\Users\c1135\AppData\Roaming",
    r"C:\Users\c1135\Documents",
]

found = []
for base in roots:
    if not os.path.isdir(base):
        continue
    for root, dirs, files in os.walk(base):
        low = root.lower()
        if any(x in low for x in ['node_modules', '\\image_cache', '\\snapshots', '\\cache\\']):
            continue
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if not (lo <= st.st_mtime <= hi):
                continue
            if st.st_size < 1_000_000:
                continue
            found.append((st.st_mtime, st.st_size, fp))

print(f"\n时间窗内 >1MB 的文件: {len(found)} 个")
for mt, sz, fp in sorted(found):
    print(f"  [{datetime.fromtimestamp(mt):%H:%M:%S}] {sz/1024/1024:8.1f}MB  {fp}")

# 单独列出 wechatauto 缓存目录
wa = Path(r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db")
print(f"\n=== wechatauto 缓存目录 ===")
if wa.exists():
    for p in sorted(wa.rglob("*")):
        if p.is_file():
            st = p.stat()
            print(f"  [{datetime.fromtimestamp(st.st_mtime):%m-%d %H:%M}] {st.st_size/1024/1024:8.1f}MB  {p}")
else:
    print("  不存在")
