"""取证: 扫描解密DB原始字节, 比对'表里能查到的' vs '文件里残留的'帖子"""
import sys, sqlite3, re
from pathlib import Path
from collections import Counter
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
raw = dec.read_bytes()
print(f"解密DB: {len(raw)/1024/1024:.1f}MB")

# --- 1. 表内实际行数 ---
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes
rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine").fetchall()
row_count = len(rows)
table_tids = set(r[0] for r in rows)
conn.close()
print(f"表内行数 (SnsTimeLine): {row_count}")

# --- 2. 原始字节里扫描 <TimelineObject> 出现次数 ---
# 每个朋友圈帖子的 content 都是 <SnsDataItem><TimelineObject>...
timeline_objs = raw.count(b'<TimelineObject>')
snsdata_items = raw.count(b'<SnsDataItem>')
create_times = raw.count(b'<createTime>')
print(f"\n原始字节扫描:")
print(f"  <SnsDataItem>    出现 {snsdata_items} 次")
print(f"  <TimelineObject> 出现 {timeline_objs} 次")
print(f"  <createTime>     出现 {create_times} 次")
print(f"\n  表内 {row_count} 条 vs 文件里 {snsdata_items} 个 SnsDataItem")
diff = snsdata_items - row_count
if diff > 0:
    print(f"  *** 文件里比表里多 {diff} 个! 可能有已删除但可恢复的数据 ***")
elif diff == 0:
    print(f"  一致 — 没有残留的已删除帖子")
else:
    print(f"  文件里反而少 {-diff} 个 (可能存在压缩/其他表共用)")

# --- 3. 提取文件里所有 createTime, 找表里没有的 ---
all_ts = [int(m) for m in re.findall(rb'<createTime>(\d{10})</createTime>', raw)]
print(f"\n文件内 createTime 总数: {len(all_ts)}")

# 表内的 createTime
table_ts = []
for tid, uname, content in rows:
    c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
    m = re.search(r"<createTime>(\d{10})</createTime>", c)
    if m:
        table_ts.append(int(m.group(1)))
print(f"表内 createTime 总数: {len(table_ts)}")

file_hist, table_hist = Counter(), Counter()
for ts in all_ts:
    file_hist[f"{datetime.fromtimestamp(ts).year}-{datetime.fromtimestamp(ts).month:02d}"] += 1
for ts in table_ts:
    table_hist[f"{datetime.fromtimestamp(ts).year}-{datetime.fromtimestamp(ts).month:02d}"] += 1

print(f"\n逐月对比 (文件残留 vs 表内):")
print(f"{'月份':<10}{'文件':>8}{'表内':>8}{'差异':>8}")
for ym in sorted(set(file_hist)|set(table_hist), reverse=True)[:20]:
    a, b = file_hist.get(ym,0), table_hist.get(ym,0)
    d = a - b
    mark = '  <-- 文件多' if d > 0 else ''
    print(f"{ym:<10}{a:>8}{b:>8}{d:>+8}{mark}")
