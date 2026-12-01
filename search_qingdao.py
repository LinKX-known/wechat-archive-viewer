"""查找: 青岛相关朋友圈 + createTime 解析失败的帖子"""
import sys, sqlite3, re
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding='utf-8')

DB = r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"
TARGET = 'wxid_p3v8v0jx3ino21'

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

conn = sqlite3.connect(DB)
conn.text_factory = bytes

rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine").fetchall()
print(f"总行数: {len(rows)}")

# ---------- 1. 搜索"青岛" ----------
print("\n" + "=" * 70)
print("搜索关键词: 青岛")
print("=" * 70)
hits = []
for tid, uname, content in rows:
    s = ds(content)
    if '青岛' in s:
        u = ds(uname)
        m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
        ts = int(m.group(1)) if m else 0
        dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,80})', s[m.end():] if m else s)
        desc = (dm.group(1).split('<')[0] if dm else '').strip()
        hits.append((ts, u, tid, desc))

print(f"命中 {len(hits)} 条")
for ts, u, tid, desc in sorted(hits, key=lambda x: x[0], reverse=True):
    t = datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M') if ts else '时间解析失败'
    mark = '★她的' if u == TARGET else ''
    print(f"  {t}  {u[:26]:28s} {mark}  {desc[:40]}")

# ---------- 2. 她 2026年5月的帖子(按 createTime) ----------
print("\n" + "=" * 70)
print("她 2026-05 的帖子 (按 createTime 筛选)")
print("=" * 70)
may_start = int(datetime(2026, 5, 1).timestamp())
may_end = int(datetime(2026, 6, 1).timestamp())
cnt = 0
for tid, uname, content in rows:
    if ds(uname) != TARGET:
        continue
    s = ds(content)
    m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
    ts = int(m.group(1)) if m else 0
    if may_start <= ts < may_end:
        dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,60})', s[m.end():])
        desc = (dm.group(1).split('<')[0] if dm else '').strip()
        print(f"  {datetime.fromtimestamp(ts):%Y-%m-%d %H:%M}  {desc[:45]}")
        cnt += 1
if cnt == 0:
    print("  (没有)")

# ---------- 3. createTime 解析情况 ----------
print("\n" + "=" * 70)
print("createTime 解析检查")
print("=" * 70)
no_time = 0
zero_time_users = Counter()
for tid, uname, content in rows:
    s = ds(content)
    m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
    if not m:
        no_time += 1
        zero_time_users[ds(uname)] += 1
print(f"  无法解析 createTime 的行: {no_time}")

# ---------- 4. 她所有帖子的完整时间列表 ----------
print("\n" + "=" * 70)
print("她所有帖子的时间列表(共多少条)")
print("=" * 70)
her = []
for tid, uname, content in rows:
    if ds(uname) != TARGET:
        continue
    s = ds(content)
    m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
    ts = int(m.group(1)) if m else 0
    dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,50})', s[m.end():] if m else s)
    desc = (dm.group(1).split('<')[0] if dm else '').strip()
    her.append((ts, desc, tid))
her.sort(reverse=True)
print(f"共 {len(her)} 条:")
for ts, desc, tid in her:
    t = datetime.fromtimestamp(ts).strftime('%Y-%m-%d') if ts else '????-??-??'
    print(f"  {t}  {desc[:40]}")

# ---------- 5. 她 user_name 在 content 里的变体 ----------
print("\n" + "=" * 70)
print("检查: 是否有 user_name 不等于她但 content 里 username 是她的行")
print("=" * 70)
mismatch = 0
for tid, uname, content in rows:
    s = ds(content)
    m = re.search(r'<username>([^<]+)</username>', s)
    if m and m.group(1) == TARGET and ds(uname) != TARGET:
        print(f"  ★ 行 user_name={ds(uname)} 但 XML username={TARGET}  tid={tid}")
        mismatch += 1
print(f"  不一致行数: {mismatch}")

conn.close()
