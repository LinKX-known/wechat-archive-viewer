"""严格统计缺失帖: 只统计与 SnsTimeLine 同 ID 空间(负数大值)的 SnsTopItem 记录"""
import sys, sqlite3
from pathlib import Path
from collections import Counter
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

tl = conn.execute("SELECT tid, user_name FROM SnsTimeLine").fetchall()
tl_tids = set(t for t, _ in tl)
print(f"SnsTimeLine: {len(tl_tids)} 条")
lo, hi = min(tl_tids), max(tl_tids)
print(f"tid 空间: {lo} ~ {hi}")

rows = conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1").fetchall()
print(f"SnsTopItem_1: {len(rows)} 条")

same_space = 0
other_space = 0
missing = []      # (tid, user, ctime)
found = 0
for tid, uname, ct in rows:
    # 同 ID 空间判定: 落在 SnsTimeLine 的负数大值区间内
    if lo <= tid <= hi:
        same_space += 1
        if tid in tl_tids:
            found += 1
        else:
            missing.append((tid, ds(uname), ct))
    else:
        other_space += 1

print(f"\n同 ID 空间记录: {same_space}")
print(f"  其中仍在 SnsTimeLine: {found}")
print(f"  已消失(缺失): {len(missing)}")
print(f"其他 ID 空间(忽略): {other_space}")

# 缺失按用户统计
per_user = Counter(u for _, u, _ in missing)
print(f"\n受影响用户: {len(per_user)} 个")
print("缺失最多的 12 人:")
for u, c in per_user.most_common(12):
    print(f"  {u[:34]:36s} 缺失 {c}")

target = 'wxid_p3v8v0jx3ino21'
hers = [(tid, ct) for tid, u, ct in missing if u == target]
print(f"\n=== 张瑜倩({target}) 缺失 {len(hers)} 条 ===")
for tid, ct in sorted(hers, key=lambda x: x[1] or 0, reverse=True):
    ts = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M') if ct else '?'
    print(f"  {ts}  tid={tid}")

# 缺失按月分布
mh = Counter()
for _, _, ct in missing:
    if ct:
        mh[datetime.fromtimestamp(ct).strftime('%Y-%m')] += 1
print(f"\n缺失记录的月份分布:")
for ym in sorted(mh, reverse=True)[:18]:
    print(f"  {ym}: {mh[ym]}")

conn.close()
