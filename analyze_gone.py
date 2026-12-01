"""分析 SnsTopItem_1 中"消失的 tid"归属哪些用户, 特别关注晚夜玉衡"""
import sys, sqlite3, re
from pathlib import Path
from collections import Counter
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
target = 'wxid_p3v8v0jx3ino21'

conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def dec_str(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

tl_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())

# 1. SnsTopItem_1 结构采样
print("=== SnsTopItem_1 采样 ===")
for row in conn.execute("SELECT tid, username, summary, create_time FROM SnsTopItem_1 LIMIT 3").fetchall():
    print(f"  tid={row[0]} username={dec_str(row[1])[:30]} summary={dec_str(row[2])[:40]} time={row[3]}")

# 2. 按用户统计: 总数 / 消失数
print("\n=== 按用户统计消失情况 (只显示消失最多的前 15) ===")
rows = conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1").fetchall()
stat = {}   # username -> [total, gone]
gone_by_user = {}
for tid, uname, ctime in rows:
    u = dec_str(uname)
    if u not in stat:
        stat[u] = [0, 0]
    stat[u][0] += 1
    if tid not in tl_tids:
        stat[u][1] += 1
        gone_by_user.setdefault(u, []).append(ctime)

top = sorted(stat.items(), key=lambda kv: kv[1][1], reverse=True)[:15]
for u, (tot, gone) in top:
    print(f"  {u[:34]:36s} 总{tot:>5}  消失{gone:>5}  ({gone*100//max(tot,1)}%)")

# 3. 她本人
print(f"\n=== 晚夜玉衡 ({target}) ===")
if target in stat:
    tot, gone = stat[target]
    print(f"  SnsTopItem_1 总记录 {tot}, 其中 tid 已消失 {gone}")
    times = sorted([t for t in gone_by_user.get(target, []) if t], reverse=True)
    print(f"  消失记录的时间分布(前20):")
    for t in times[:20]:
        print(f"    {datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M')}")
else:
    # 尝试模糊匹配
    cands = [u for u in stat if target in u or u in target]
    print(f"  未精确匹配, 模糊候选: {cands[:5]}")

# 4. 全网消失记录的时间分布（按月）
print("\n=== 全库消失记录按月分布 ===")
mhist = Counter()
for u, times in gone_by_user.items():
    for t in times:
        if t:
            mhist[datetime.fromtimestamp(t).strftime('%Y-%m')] += 1
for ym in sorted(mhist.keys(), reverse=True)[:18]:
    print(f"  {ym}: {mhist[ym]}")

conn.close()
