"""全量盘点: 本机所有含 SnsTimeLine 的明文库, 记录时间/行数/她的条数"""
import os, sqlite3, sys
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'
MARKER = b'SnsTimeLine'

roots = [
    r"C:\Users\c1135\Desktop",
    r"C:\Users\c1135\AppData\Local\Temp",
    r"C:\Users\c1135\AppData\Roaming\Python",
    r"C:\Users\c1135\Documents",
    r"C:\Users\c1135\AppData\Roaming\Tencent",
]

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

hits = []
seen = set()
for base in roots:
    if not os.path.isdir(base):
        continue
    for root, dirs, files in os.walk(base):
        low = root.lower()
        if any(x in low for x in ['node_modules', '\\.git', 'site-packages']):
            continue
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if st.st_size < 500_000:      # 朋友圈库至少几 MB
                continue
            if st.st_size > 500 * 1024 * 1024:
                continue
            if fp in seen:
                continue
            seen.add(fp)
            try:
                with open(fp, 'rb') as fh:
                    head = fh.read(4096)
                if b'SQLite format 3' not in head:
                    continue
                # 表名在第一页
                with open(fp, 'rb') as fh:
                    blob = fh.read(600_000)
                if MARKER not in blob:
                    continue
                hits.append((fp, st.st_mtime, st.st_size))
            except Exception:
                continue

print(f"找到 {len(hits)} 个明文朋友圈库:\n")
rows = []
for fp, mt, sz in hits:
    try:
        conn = sqlite3.connect(fp, timeout=5)
        conn.text_factory = bytes
        total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        hers = 0
        for (u,) in conn.execute("SELECT user_name FROM SnsTimeLine").fetchall():
            if ds(u) == TARGET:
                hers += 1
        conn.close()
        rows.append((mt, total, hers, sz, fp))
    except Exception as e:
        rows.append((mt, -1, -1, sz, fp + f"  [ERR {str(e)[:30]}]"))

rows.sort(key=lambda x: x[0])
print(f"{'时间':<20}{'总行':>8}{'她的':>7}{'MB':>8}  路径")
print("-" * 110)
for mt, total, hers, sz, fp in rows:
    t = datetime.fromtimestamp(mt).strftime('%m-%d %H:%M:%S')
    print(f"{t:<20}{total:>8}{hers:>7}{sz/1024/1024:>8.1f}  {fp}")

# 特别关注 14:00~17:00
print("\n=== 14:00~17:30 之间的副本 ===")
n = 0
for mt, total, hers, sz, fp in rows:
    h = datetime.fromtimestamp(mt)
    if h.hour * 60 + h.minute >= 14*60 and h.hour * 60 + h.minute <= 17*60+30:
        print(f"  {h:%H:%M:%S}  总{total} 她{hers}  {fp}")
        n += 1
if n == 0:
    print("  没有该时间段的明文副本")
