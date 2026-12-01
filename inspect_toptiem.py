"""彻底搞清 SnsTopItem_1 结构与语义"""
import sys, sqlite3
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

def ds(v):
    if isinstance(v, bytes):
        try:
            return v.decode('utf-8')
        except Exception:
            return f"<bin:{len(v)}>"
    return v

print("=== SnsTopItem_1 结构 ===")
cols = conn.execute('PRAGMA table_info("SnsTopItem_1")').fetchall()
for c in cols:
    print(f"  {ds(c[1]):<20} {ds(c[2])}")

print("\n=== 完整一行(所有列) ===")
row = conn.execute("SELECT * FROM SnsTopItem_1 LIMIT 1").fetchone()
names = [ds(c[1]) for c in cols]
for n, v in zip(names, row):
    print(f"  {n:<20} = {ds(v)}")

print("\n=== 同一 tid 出现几次? (tid 是否唯一) ===")
dup = conn.execute("""
  SELECT COUNT(*) FROM (
    SELECT tid FROM SnsTopItem_1 GROUP BY tid HAVING COUNT(*) > 1
  )
""").fetchone()[0]
total = conn.execute("SELECT COUNT(*) FROM SnsTopItem_1").fetchone()[0]
uniq = conn.execute("SELECT COUNT(DISTINCT tid) FROM SnsTopItem_1").fetchone()[0]
print(f"  总行 {total}, 唯一 tid {uniq}, 重复 tid 组数 {dup}")

print("\n=== tidx 列的非零值统计 ===")
for n in names:
    if n.startswith('tidx'):
        nz = conn.execute(f'SELECT COUNT(*) FROM SnsTopItem_1 WHERE "{n}" != 0').fetchone()[0]
        print(f"  {n}: 非零 {nz}")

print("\n=== 某用户的全部行 ===")
u = 'wxid_p3v8v0jx3ino21'
for r in conn.execute("SELECT * FROM SnsTopItem_1").fetchall():
    if ds(r[names.index('username')]) == u:
        print("  " + " | ".join(f"{n}={ds(v)}" for n, v in zip(names, r)))
        break

conn.close()
