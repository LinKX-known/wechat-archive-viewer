"""验证 SnsTopItem_1 的 tid 是否与 SnsTimeLine 同一 ID 空间 (Python侧过滤)"""
import sys, sqlite3
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
target = 'wxid_p3v8v0jx3ino21'
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

tl_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
print(f"SnsTimeLine: {len(tl_tids)} 个 tid, 范围 {min(tl_tids)} ~ {max(tl_tids)}")

rows = conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1").fetchall()
hers = [(tid, ct) for tid, un, ct in rows if ds(un) == target]
print(f"\n她的 SnsTopItem_1 记录: {len(hers)} 条")

present = [(t, c) for t, c in hers if t in tl_tids]
gone = [(t, c) for t, c in hers if t not in tl_tids]
print(f"  存在于 SnsTimeLine: {len(present)}")
print(f"  不存在: {len(gone)}")

print(f"\n'不存在'的 tid 形态:")
pos_small = neg_huge = other = 0
for tid, ctime in sorted(gone, key=lambda x: x[1] or 0, reverse=True):
    if 0 < tid < 10**11:
        pos_small += 1
        kind = '正数小值 => 不是 SnsTimeLine 的 tid 空间'
    elif tid < 0:
        neg_huge += 1
        kind = '负数大值 => 像真 tid'
    else:
        other += 1
        kind = '其他'
    ts = datetime.fromtimestamp(ctime).strftime('%Y-%m-%d %H:%M') if ctime else '?'
    print(f"  {ts}  tid={tid:<22} {kind}")

print(f"\n汇总: 正数小值={pos_small}, 负数大值={neg_huge}, 其他={other}")
if neg_huge:
    print(f"\n=> 有 {neg_huge} 条负数 tid 符合 SnsTimeLine 格式但表中没有 => 这些帖子确实从 SnsTimeLine 消失了")
if pos_small:
    print(f"=> 另有 {pos_small} 条是别的 ID 空间, 之前 56% 的结论含误报")

print(f"\n'存在'样本 tid: {[p[0] for p in present[:5]]}")

conn.close()
