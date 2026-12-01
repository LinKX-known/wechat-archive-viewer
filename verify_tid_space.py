"""验证 SnsTopItem_1 的 tid 是否与 SnsTimeLine 同一 ID 空间"""
import sys, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
target = 'wxid_p3v8v0jx3ino21'
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

tl_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
print(f"SnsTimeLine tid 样本: {sorted(list(tl_tids))[:3]}")
print(f"SnsTimeLine tid 范围: min={min(tl_tids)} max={max(tl_tids)}")

rows = conn.execute(
    "SELECT tid, create_time FROM SnsTopItem_1 WHERE username=?", (target.encode(),)
).fetchall()
print(f"\n她的 SnsTopItem_1 记录 {len(rows)} 条:")

gone, present = [], []
for tid, ctime in rows:
    (present if tid in tl_tids else gone).append((tid, ctime))

print(f"  在 SnsTimeLine 中存在: {len(present)}")
print(f"  不存在: {len(gone)}")

print(f"\n'不存在'的 tid 明细:")
pos_small = 0
neg_huge = 0
for tid, ctime in sorted(gone, key=lambda x: x[1] or 0, reverse=True):
    kind = '正数小值(不同ID空间)' if 0 < tid < 10**11 else ('负数大值(像真tid)' if tid < 0 else '其他')
    if 0 < tid < 10**11: pos_small += 1
    elif tid < 0: neg_huge += 1
    print(f"  tid={tid:<22} time={ctime}  {kind}")

print(f"\n结论: 正数小值 {pos_small} 条, 负数大值 {neg_huge} 条")
if pos_small > 0:
    print("  => SnsTopItem_1 的 tid 混入了非 SnsTimeLine 的 ID, 之前的'消失56%'不可靠")
if neg_huge > 0:
    print(f"  => 有 {neg_huge} 条负数 tid 确实像真 tid 但表中不存在, 可能真的被删")

# 对照: 存在的那些 tid 数值形态
print(f"\n'存在'的 tid 样本:")
for tid, ctime in present[:5]:
    print(f"  tid={tid}")

conn.close()
