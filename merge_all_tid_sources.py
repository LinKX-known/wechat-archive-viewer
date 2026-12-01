"""合并所有表的 tid 来源, 推算她历史上到底存在过多少条帖子"""
import sys, sqlite3
from pathlib import Path
from datetime import datetime
from collections import defaultdict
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

# 1. 当前存在的帖子
present = {}   # tid -> (user, ctime)
import re
for tid, uname, content in conn.execute("SELECT tid, user_name, content FROM SnsTimeLine"):
    s = content.decode('utf-8', 'replace') if isinstance(content, bytes) else (content or '')
    m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
    present[tid] = (ds(uname), int(m.group(1)) if m else 0)

hers_present = {t: v for t, v in present.items() if v[0] == TARGET}
print(f"SnsTimeLine 现存: {len(present)} 条, 她的 {len(hers_present)} 条")

# 2. 各表的 tid 来源
sources = defaultdict(dict)   # source -> {tid: extra_info}

# SnsTopItem_1
for tid, uname, ct in conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1"):
    u = ds(uname)
    if u == TARGET and tid is not None:
        sources['SnsTopItem_1'][tid] = ct

# SnsUserTimeLineBreakFlagV2
for tid, hb, lb, bf, uname in conn.execute(
        "SELECT tid, tid_heigh_bit, tid_low_bit, break_flag, user_name FROM SnsUserTimeLineBreakFlagV2"):
    if ds(uname) == TARGET and tid is not None:
        sources['SnsUserTimeLineBreakFlagV2'][tid] = None

# SnsMessage_tmp3: 她作为 from_username 的互动, feed_id 指向别人的帖子
her_interactions = 0
for (fid,) in conn.execute("SELECT feed_id FROM SnsMessage_tmp3 WHERE from_username=?", (TARGET.encode(),)):
    her_interactions += 1

# 3. 汇总
print(f"\n各表中她的 tid 引用:")
all_tids = set(hers_present.keys())
for src, d in sources.items():
    in_db = sum(1 for t in d if t in present)
    not_in_db = len(d) - in_db
    print(f"  {src}: {len(d)} 个 tid, 其中在 SnsTimeLine: {in_db}, 已不存在: {not_in_db}")
    all_tids |= set(d.keys())

print(f"\n她的互动记录(SnsMessage_tmp3 from_username=她): {her_interactions} 条")

# 4. 她的帖子总引用数 vs 现存
print("\n" + "=" * 70)
print("她去重后的帖子总数推算")
print("=" * 70)
print(f"  所有表引用到的去重 tid: {len(all_tids)}")
print(f"  其中现存于 SnsTimeLine: {len([t for t in all_tids if t in present])}")
print(f"  已从库中消失: {len([t for t in all_tids if t not in present])}")

# 5. 她现存帖子的月份分布
print("\n她现存的 51 条按月份分布:")
mh = defaultdict(int)
for t, (u, ct) in hers_present.items():
    if ct:
        mh[datetime.fromtimestamp(ct).strftime('%Y-%m')] += 1
for ym in sorted(mh, reverse=True):
    print(f"  {ym}: {mh[ym]}")

# 6. 消失帖子的日期(来自 SnsTopItem_1 的 create_time)
print("\n她已消失的帖子(按 SnsTopItem_1 记录):")
gone = []
for tid, ct in sources['SnsTopItem_1'].items():
    if tid not in present and ct:
        gone.append((ct, tid))
for ct, tid in sorted(gone, reverse=True):
    print(f"  {datetime.fromtimestamp(ct):%Y-%m-%d %H:%M}  tid={tid}")

print(f"\n合计: 现存 {len(hers_present)} 条 + 消失 {len(gone)} 条 = {len(hers_present) + len(gone)} 条")

conn.close()
