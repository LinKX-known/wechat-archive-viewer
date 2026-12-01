"""量化: SnsTopItem_1 中引用但 SnsTimeLine 已不存在的"真 tid"总量"""
import sys, sqlite3
from pathlib import Path
from collections import Counter
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

tl_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
# 合法 tid 范围（SnsTimeLine 的负数大值空间）
lo, hi = min(tl_tids), max(tl_tids)
# 放宽 10% 边界，判定"像真 tid"
span = hi - lo
valid_lo = lo - int(span * 0.1)
valid_hi = hi + int(span * 0.1)
print(f"SnsTimeLine tid 范围: {lo} ~ {hi}")

rows = conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1").fetchall()
print(f"SnsTopItem_1 总记录: {len(rows)}")

per_user_total = Counter()
per_user_gone = Counter()
gone_months = Counter()
gone_examples = []

for tid, uname, ctime in rows:
    u = ds(uname)
    per_user_total[u] += 1
    if tid in tl_tids:
        continue
    # 只统计"像真 tid"的
    if valid_lo <= tid <= valid_hi:
        per_user_gone[u] += 1
        if ctime:
            gone_months[datetime.fromtimestamp(ctime).strftime('%Y-%m')] += 1
        if len(gone_examples) < 10:
            gone_examples.append((u, tid, ctime))

total_gone = sum(per_user_gone.values())
users_with_gone = len(per_user_gone)
print(f"\n真 tid 已消失的记录: {total_gone} 条, 涉及 {users_with_gone} 个用户")
print(f"受影响用户占比: {users_with_gone}/{len(per_user_total)} = {users_with_gone*100//max(len(per_user_total),1)}%")

print(f"\n消失最多的前 12 个用户:")
for u, g in per_user_gone.most_common(12):
    t = per_user_total[u]
    print(f"  {u[:30]:32s} 消失{g:>4} / 记录{t:>5}  ({g*100//max(t,1)}%)")

print(f"\n消失记录的月份分布(前15):")
for ym, c in sorted(gone_months.items(), reverse=True)[:15]:
    print(f"  {ym}: {c}")

# 她的情况
target = 'wxid_p3v8v0jx3ino21'
print(f"\n=== 她 ({target}) ===")
print(f"  SnsTopItem 记录: {per_user_total.get(target,0)}")
print(f"  其中真 tid 已消失: {per_user_gone.get(target,0)}")
print(f"  SnsTimeLine 现存: 48")
print(f"  推算历史总数: {48 + per_user_gone.get(target,0)}")

conn.close()
