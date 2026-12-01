"""用 SnsTopItem_1 交叉验证: 是否存在已从 SnsTimeLine 消失的 tid"""
import sys, sqlite3
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
target = 'wxid_p3v8v0jx3ino21'

conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

# SnsTimeLine 现有 tid
tl_tids = set()
for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall():
    tl_tids.add(t)
print(f"SnsTimeLine 现有 tid 数: {len(tl_tids)}")

# SnsTopItem_1 中她的记录
top_rows = conn.execute(
    "SELECT tid, summary, create_time, is_read FROM SnsTopItem_1 WHERE username=?",
    (target.encode(),)
).fetchall()
print(f"SnsTopItem_1 中她的记录: {len(top_rows)} 条")

missing = []
present = 0
for tid, summary, ctime, is_read in top_rows:
    if tid in tl_tids:
        present += 1
    else:
        s = summary.decode('utf-8', errors='replace') if isinstance(summary, bytes) else (summary or '')
        missing.append((tid, ctime, s))

print(f"  tid 仍存在于 SnsTimeLine: {present}")
print(f"  *** tid 已从 SnsTimeLine 消失: {len(missing)} ***")

if missing:
    print(f"\n消失的记录明细 (按时间倒序):")
    miss_sorted = sorted(missing, key=lambda x: (x[1] or 0), reverse=True)
    for tid, ctime, s in miss_sorted:
        ts = datetime.fromtimestamp(ctime).strftime('%Y-%m-%d %H:%M') if ctime else '?'
        print(f"  {ts}  tid={tid}  {s[:50]}")

# 同样检查 SnsUserTimeLineBreakFlagV2 的 7 个 tid
print("\n--- SnsUserTimeLineBreakFlagV2 ---")
fl = conn.execute(
    "SELECT tid, break_flag FROM SnsUserTimeLineBreakFlagV2 WHERE user_name=?",
    (target.encode(),)
).fetchall()
for tid, bf in fl:
    exists = tid in tl_tids
    print(f"  tid={tid} break_flag={bf} 在SnsTimeLine中={exists}")

# 全表统计: 有多少 tid 只存在于 SnsTopItem 而不在 SnsTimeLine
all_top = conn.execute("SELECT COUNT(*) FROM SnsTopItem_1").fetchone()[0]
all_top_tids = conn.execute("SELECT tid FROM SnsTopItem_1").fetchall()
gone_total = sum(1 for (t,) in all_top_tids if t not in tl_tids)
print(f"\n全库视角: SnsTopItem_1 共 {all_top} 条, 其中 tid 已不在 SnsTimeLine 的: {gone_total} ({gone_total*100//max(all_top,1)}%)")

conn.close()
