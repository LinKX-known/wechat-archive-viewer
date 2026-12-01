"""检查她另一个账号(jbxe19)的五一朋友圈 + 全库搜索 2026-05-01~05-07 所有帖子"""
import sys, sqlite3, re
from pathlib import Path
from datetime import datetime
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')

DB = r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"
A1 = 'wxid_p3v8v0jx3ino21'   # 晚夜玉衡(3ino21)
A2 = 'wxid_dgcwvqv9jbxe19'   # Delayney-(jbxe19)

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

conn = sqlite3.connect(DB)
conn.text_factory = bytes

rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine").fetchall()

may_start = int(datetime(2026, 5, 1).timestamp())
may_end = int(datetime(2026, 5, 8).timestamp())

print("=" * 74)
print("1) 两个张瑜倩账号的五一(05-01~05-07)朋友圈")
print("=" * 74)
for label, tid_target in [("晚夜玉衡 3ino21", A1), ("Delayney- jbxe19", A2)]:
    hits = []
    total_her = 0
    for tid, uname, content in rows:
        if ds(uname) != tid_target:
            continue
        total_her += 1
        s = ds(content)
        m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
        if not m:
            continue
        ts = int(m.group(1))
        if may_start <= ts < may_end:
            dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,60})', s[m.end():])
            desc = (dm.group(1).split('<')[0] if dm else '').strip()
            hits.append((ts, desc, s.count('<url>')))
    print(f"\n{label}: 总 {total_her} 条, 五一期间 {len(hits)} 条")
    for ts, desc, nimg in sorted(hits, reverse=True):
        print(f"   {datetime.fromtimestamp(ts):%Y-%m-%d %H:%M}  图{nimg}  {desc[:45]}")

print("\n" + "=" * 74)
print("2) 全库: 2026-05-01 ~ 05-07 期间所有帖子(不限作者)")
print("=" * 74)
all_may = []
for tid, uname, content in rows:
    s = ds(content)
    m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
    if not m:
        continue
    ts = int(m.group(1))
    if may_start <= ts < may_end:
        dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,60})', s[m.end():])
        desc = (dm.group(1).split('<')[0] if dm else '').strip()
        all_may.append((ts, ds(uname), desc, s.count('<url>')))
all_may.sort(reverse=True)
print(f"共 {len(all_may)} 条")
for ts, u, desc, nimg in all_may[:50]:
    print(f"  {datetime.fromtimestamp(ts):%m-%d %H:%M}  {u[:24]:26s} 图{nimg}  {desc[:40]}")

print("\n" + "=" * 74)
print("3) 全库搜索 '青岛'/'qingdao'/'QD' 在她两个账号的帖子里")
print("=" * 74)
n = 0
for tid, uname, content in rows:
    u = ds(uname)
    if u not in (A1, A2):
        continue
    s = ds(content)
    if '青岛' in s or 'qingdao' in s.lower():
        m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
        ts = int(m.group(1)) if m else 0
        print(f"  命中 {u}: {datetime.fromtimestamp(ts):%Y-%m-%d}" if ts else f"  命中 {u}")
        n += 1
print(f"  共 {n} 条")

print("\n" + "=" * 74)
print("4) 2026-05 全月各作者发帖数(前20)")
print("=" * 74)
mm_start = int(datetime(2026, 5, 1).timestamp())
mm_end = int(datetime(2026, 6, 1).timestamp())
cnt = Counter()
for tid, uname, content in rows:
    s = ds(content)
    m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
    if not m:
        continue
    ts = int(m.group(1))
    if mm_start <= ts < mm_end:
        cnt[ds(uname)] += 1
print(f"2026-05 总帖子: {sum(cnt.values())}, 作者数 {len(cnt)}")
for u, c in cnt.most_common(20):
    print(f"  {u[:30]:32s} {c}")

conn.close()
