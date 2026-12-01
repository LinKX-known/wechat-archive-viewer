"""去重后的精确缺失统计"""
import sys, sqlite3
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

tl_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
lo, hi = min(tl_tids), max(tl_tids)

rows = conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1").fetchall()

seen = {}   # tid -> (user, ctime)
for tid, uname, ct in rows:
    if not (lo <= tid <= hi):
        continue
    if tid in tl_tids:
        continue
    if tid not in seen:
        seen[tid] = (ds(uname), ct)

print(f"去重后缺失帖子总数: {len(seen)}")

per_user = Counter(u for u, _ in seen.values())
print(f"受影响用户: {len(per_user)} / 308")

target = 'wxid_p3v8v0jx3ino21'
hers = [(ct, tid) for tid, (u, ct) in seen.items() if u == target]
print(f"\n=== 张瑜倩 缺失 {len(hers)} 条(去重) ===")
for ct, tid in sorted(hers, key=lambda x: x[0] or 0, reverse=True):
    ts = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M') if ct else '?'
    print(f"  {ts}")

print(f"\n她的现存(含快照补回) = 51, 加上缺失 {len(hers)} = 约 {51+len(hers)} 条")

print("\n缺失最多的 10 人(去重):")
for u, c in per_user.most_common(10):
    print(f"  {u[:34]:36s} {c}")

# 全库现存 vs 缺失 按月
mh = Counter()
cur_h = Counter()
for tid, (u, ct) in seen.items():
    if ct:
        mh[datetime.fromtimestamp(ct).strftime('%Y-%m')] += 1
conn.close()

import sqlite3 as s3
c2 = s3.connect(str(dec)); c2.text_factory = bytes
for (content,) in c2.execute("SELECT content FROM SnsTimeLine").fetchall():
    s = content.decode('utf-8','replace') if isinstance(content, bytes) else (content or '')
    import re
    m = re.search(r'<createTime>(\d{10})</createTime>', s)
    if m:
        cur_h[datetime.fromtimestamp(int(m.group(1))).strftime('%Y-%m')] += 1
c2.close()

print(f"\n{'月份':<9}{'现存':>7}{'缺失':>7}{'原有估算':>9}")
for ym in sorted(set(cur_h)|set(mh), reverse=True)[:15]:
    a, b = cur_h.get(ym,0), mh.get(ym,0)
    print(f"{ym:<9}{a:>7}{b:>7}{a+b:>9}")
