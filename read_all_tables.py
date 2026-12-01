"""完整读取 sns.db 的每一张表: 结构、行数、样本、是否含帖子内容"""
import sys, sqlite3, re
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

DB = r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"
TARGET = 'wxid_p3v8v0jx3ino21'

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return f"<bin {len(v)}b>"
    return v

conn = sqlite3.connect(DB)
conn.text_factory = bytes

tables = [ds(t[0]) for t in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]

print("=" * 82)
print(f"sns.db 全部 {len(tables)} 张表完整读取")
print("=" * 82)

for t in tables:
    print(f"\n{'─'*82}")
    print(f"表: {t}")
    print(f"{'─'*82}")

    cols = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
    col_desc = []
    for c in cols:
        col_desc.append(f"{ds(c[1])}:{ds(c[2])}")
    print(f"  列({len(cols)}): {', '.join(col_desc)}")

    try:
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    except Exception as e:
        print(f"  行数读取失败: {e}")
        continue
    print(f"  行数: {n}")

    if n == 0:
        continue

    # 样本 2 行
    try:
        rows = conn.execute(f'SELECT * FROM "{t}" LIMIT 2').fetchall()
        for i, r in enumerate(rows, 1):
            vals = []
            for c, v in zip(cols, r):
                s = ds(v)
                if isinstance(s, str) and len(s) > 90:
                    s = s[:90] + '...'
                vals.append(f"{ds(c[1])}={s}")
            print(f"  样本{i}: " + " | ".join(vals))
    except Exception as e:
        print(f"  样本读取失败: {e}")

    # 是否含帖子 XML / 她的 wxid
    hit_xml = 0
    hit_her = 0
    scanned = 0
    try:
        for r in conn.execute(f'SELECT * FROM "{t}" LIMIT 3000'):
            scanned += 1
            blob = ' '.join(str(ds(v)) for v in r)
            if '<createTime>' in blob or '<contentDesc>' in blob or '<SnsDataItem' in blob:
                hit_xml += 1
            if TARGET in blob:
                hit_her += 1
    except Exception:
        pass
    print(f"  扫描 {scanned} 行: 含帖子XML {hit_xml} 行, 含她wxid {hit_her} 行")

    # 对含她 wxid 的表，抽样看内容
    if hit_her > 0 and t not in ('SnsTimeLine',):
        print(f"  → 该表含她的记录, 抽样 3 条:")
        cnt = 0
        for r in conn.execute(f'SELECT * FROM "{t}"'):
            blob = ' '.join(str(ds(v)) for v in r)
            if TARGET in blob:
                s = blob[:300]
                print(f"     {s}")
                cnt += 1
                if cnt >= 3:
                    break

conn.close()

print(f"\n{'='*82}")
print("读取完成")
print(f"{'='*82}")
