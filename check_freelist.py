"""对比 17:30 副本 vs 当前库的页统计, 判断是否有大量删除留下的空闲页"""
import sys, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

dbs = [
    ("17:30 副本", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db"),
    ("17:48 备份", r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db"),
    ("当前库",     r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"),
]

for label, path in dbs:
    if not Path(path).exists():
        print(f"{label}: 不存在")
        continue
    conn = sqlite3.connect(path)
    pc = conn.execute("PRAGMA page_count").fetchone()[0]
    fl = conn.execute("PRAGMA freelist_count").fetchone()[0]
    ps = conn.execute("PRAGMA page_size").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    top = conn.execute("SELECT COUNT(*) FROM SnsTopItem_1").fetchone()[0]
    msg = conn.execute("SELECT COUNT(*) FROM SnsMessage_tmp3").fetchone()[0]
    conn.close()
    print(f"{label}")
    print(f"   页数={pc}  空闲页={fl} ({fl*100//max(pc,1)}%)  页大小={ps}  文件={pc*ps/1024/1024:.1f}MB")
    print(f"   SnsTimeLine={total}  SnsTopItem_1={top}  SnsMessage_tmp3={msg}")
