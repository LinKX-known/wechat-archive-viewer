"""按 content XML 内的 <username> 重新统计作者, 与 user_name 列对比"""
import sys, sqlite3, re
from pathlib import Path
from collections import Counter
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

target = 'wxid_p3v8v0jx3ino21'
target_b = target.encode()

# --- A. 列统计 ---
col_rows = conn.execute(
    "SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (target_b,)
).fetchone()[0]
print(f"A. user_name 列等于她: {col_rows} 条")

# --- B. content 中包含她 wxid 的行数 ---
content_rows = conn.execute(
    "SELECT COUNT(*) FROM SnsTimeLine WHERE CAST(content AS TEXT) LIKE ?", (f'%{target}%',)
).fetchone()[0]
print(f"B. content 里出现她 wxid 的行: {content_rows} 条")

# --- C. content XML 内 <username> 等于她 ---
all_rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine").fetchall()
print(f"   (全表扫描 {len(all_rows)} 行...)")

xml_author_count = 0
mismatch = []          # user_name != xml username
author_by_xml = Counter()
for tid, uname, content in all_rows:
    c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else (content or '')
    u = uname.decode('utf-8', errors='replace') if isinstance(uname, bytes) else (uname or '')
    m = re.search(r'<username>([^<]+)</username>', c)
    xml_u = m.group(1).strip() if m else ''
    if xml_u:
        author_by_xml[xml_u] += 1
    if xml_u and u and xml_u != u:
        mismatch.append((tid, u, xml_u))
    if xml_u == target:
        xml_author_count += 1

print(f"C. content XML 中 <username>=她 的行: {xml_author_count} 条")
print(f"D. user_name 与 XML 作者不一致的行: {len(mismatch)} 条")
for tid, u, x in mismatch[:10]:
    print(f"     列={u}  XML={x}  tid={tid}")

# --- E. 她作为作者的两种口径差异 ---
col_tids = set()
for (tid,) in conn.execute("SELECT tid FROM SnsTimeLine WHERE user_name=?", (target_b,)).fetchall():
    col_tids.add(tid)

xml_tids = set()
for tid, uname, content in all_rows:
    c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else (content or '')
    m = re.search(r'<username>([^<]+)</username>', c)
    if m and m.group(1).strip() == target:
        xml_tids.add(tid)

only_col = col_tids - xml_tids
only_xml = xml_tids - col_tids
print(f"\nE. 只在列里(列=她, XML不是她): {len(only_col)} 条")
print(f"   只在XML里(列不是她, XML是她): {len(only_xml)} 条")
print(f"   并集(真实作者总数): {len(col_tids | xml_tids)} 条")

# 列出"只在XML里"的那些帖子的时间
if only_xml:
    print(f"\n   仅在XML中判定为她的帖子(前15条):")
    cnt = 0
    for tid, uname, content in all_rows:
        if tid in only_xml:
            c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else (content or '')
            u = uname.decode('utf-8', errors='replace') if isinstance(uname, bytes) else (uname or '')
            m = re.search(r'<createTime>(\d+)</createTime>', c)
            ts = datetime.fromtimestamp(int(m.group(1))).strftime('%Y-%m-%d') if m else '?'
            dm = re.search(r'<contentDesc>([\s\S]{0,40})', c)
            desc = dm.group(1).split('<')[0] if dm else ''
            print(f"     [{ts}] 列={u[:22]:24s} {desc[:30]}")
            cnt += 1
            if cnt >= 15: break

conn.close()
