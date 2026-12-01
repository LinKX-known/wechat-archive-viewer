"""严格验证: "消失的 tid" 是否真的不在 sns.db 的任何表里"""
import sys, sqlite3, random
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
dec = Path(r"C:\Users\c1135\Documents\xwechat_files\xid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db".replace('xid_','wxid_'))
# 用干净的明文库(.old 恢复的那份已在正式路径)
dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")

conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else v

tl_tids = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
print(f"SnsTimeLine: {len(tl_tids)} 个 tid")

top = conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1").fetchall()
lo, hi = min(tl_tids), max(tl_tids)
span = hi - lo
valid_lo, valid_hi = lo - int(span*0.1), hi + int(span*0.1)

gone = []
for tid, uname, ct in top:
    if tid in tl_tids:
        continue
    if valid_lo <= tid <= valid_hi:
        gone.append((tid, ds(uname), ct))

print(f"SnsTopItem_1 中格式合法但不在 SnsTimeLine 的: {len(gone)}")
print(f"SnsTopItem_1 总行数: {len(top)}")

# 全库所有表
tables = [ds(t[0]) for t in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f"库里表: {tables}")

# 抽样 15 个 gone tid, 在所有表的数值列里找
sample = random.Random(42).sample(gone, min(15, len(gone)))
print(f"\n抽样 {len(sample)} 个 gone tid 全库搜索:")
found_elsewhere = 0
for tid, uname, ct in sample:
    hits = []
    for t in tables:
        cols = [ds(c[1]) for c in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
        for c in cols:
            try:
                n = conn.execute(f'SELECT COUNT(*) FROM "{t}" WHERE "{c}" = ?', (tid,)).fetchone()[0]
                if n:
                    hits.append(f"{t}.{c}x{n}")
            except Exception:
                pass
    if hits:
        found_elsewhere += 1
        print(f"  tid={tid} -> 在其他表找到: {hits}")
    else:
        print(f"  tid={tid} -> 全库不存在 (真的被删了)  user={uname[:24]}")

print(f"\n结论: {len(sample)-found_elsewhere}/{len(sample)} 确实全库不存在")

# 统计: 这些 gone 记录的时间范围
from datetime import datetime
ts = sorted([ct for _, _, ct in gone if ct])
if ts:
    print(f"\ngone 记录时间范围: {datetime.fromtimestamp(ts[0]):%Y-%m-%d} ~ {datetime.fromtimestamp(ts[-1]):%Y-%m-%d}")
conn.close()
