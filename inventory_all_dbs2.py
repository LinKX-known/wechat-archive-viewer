"""全量盘点: 任何能被 sqlite3 打开且含 SnsTimeLine 表的文件"""
import os, sqlite3, sys
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'

roots = [
    r"C:\Users\c1135\Desktop",
    r"C:\Users\c1135\AppData\Local\Temp",
    r"C:\Users\c1135\AppData\Roaming\Tencent",
    r"C:\Users\c1135\Documents",
    r"C:\Users\c1135\AppData\Roaming\Python",
]

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

found = []
checked = 0
seen = set()
for base in roots:
    if not os.path.isdir(base):
        continue
    for root, dirs, files in os.walk(base):
        low = root.lower()
        if any(x in low for x in ['node_modules', '\\.git', 'site-packages', '\\image_cache']):
            continue
        for fn in files:
            fp = os.path.join(root, fn)
            if fp in seen:
                continue
            seen.add(fp)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if st.st_size < 6_000_000 or st.st_size > 600_000_000:
                continue
            checked += 1
            try:
                conn = sqlite3.connect(f"file:{fp}?mode=ro", uri=True, timeout=3)
                names = [ds(t[0]) for t in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                if 'SnsTimeLine' not in names:
                    conn.close()
                    continue
                total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
                hers = 0
                for (u,) in conn.execute("SELECT user_name FROM SnsTimeLine").fetchall():
                    if ds(u) == TARGET:
                        hers += 1
                conn.close()
                found.append((st.st_mtime, total, hers, st.st_size, fp))
            except Exception:
                continue

print(f"扫描 {checked} 个 >6MB 的 SQLite 候选文件, 命中 {len(found)} 个朋友圈库\n")
found.sort(key=lambda x: x[0])
print(f"{'时间':<20}{'总行':>8}{'她的':>7}{'MB':>8}  路径")
print("-" * 112)
for mt, total, hers, sz, fp in found:
    print(f"{datetime.fromtimestamp(mt):%m-%d %H:%M:%S}  {total:>8}{hers:>7}{sz/1024/1024:>8.1f}  {fp}")

print("\n=== 14:00~17:30 副本 ===")
n = 0
for mt, total, hers, sz, fp in found:
    d = datetime.fromtimestamp(mt)
    mins = d.hour*60 + d.minute
    if 14*60 <= mins <= 17*60+30:
        print(f"  {d:%H:%M:%S}  总{total} 她{hers}  {fp}")
        n += 1
if n == 0:
    print("  无")
