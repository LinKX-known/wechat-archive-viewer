import sys, sqlite3
sys.stdout.reconfigure(encoding='utf-8')

decrypted = r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted"
conn = sqlite3.connect(decrypted + r"\contact\contact.db")
conn.row_factory = sqlite3.Row

rows = conn.execute("""
    SELECT username, nick_name, remark, big_head_url, small_head_url, local_type
    FROM contact WHERE remark LIKE '%张瑜倩%' OR nick_name LIKE '%张瑜倩%'
""").fetchall()

print("Two 张瑜倩 accounts:")
for r in rows:
    print(f"\n  username: {r['username']}")
    print(f"  nick_name: {r['nick_name']}")
    print(f"  remark: {r['remark']}")
    print(f"  local_type: {r['local_type']}")
    print(f"  avatar: {(r['big_head_url'] or '')[:100]}")
conn.close()

# Check SNS posts count and time range for each
conn2 = sqlite3.connect(decrypted + r"\sns\sns.db")
import re
from datetime import datetime

for wxid in ['wxid_dgcwvqv9jbxe19', 'wxid_p3v8v0jx3ino21']:
    rows = conn2.execute(
        "SELECT content FROM SnsTimeLine WHERE user_name=?", (wxid,)
    ).fetchall()
    times = []
    for (content,) in rows:
        c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
        m = re.search(r"<createTime>(\d+)</createTime>", c)
        if m:
            times.append(int(m.group(1)))
    if times:
        print(f"\n{wxid}: {len(rows)} posts")
        print(f"  Time range: {datetime.fromtimestamp(min(times)).strftime('%Y-%m-%d')} ~ {datetime.fromtimestamp(max(times)).strftime('%Y-%m-%d')}")
conn2.close()
