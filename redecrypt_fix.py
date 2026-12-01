"""正确导出: 保持 TEXT 类型, 合入快照中的额外行"""
import sys, shutil, sqlite3, json
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
out_db = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
old_db = out_db.with_suffix('.db.old')

# --- 1. 先看 .old 是否可用的干净明文库 ---
if old_db.exists():
    try:
        c = sqlite3.connect(str(old_db))
        t = c.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        her = c.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
        ty = c.execute("SELECT typeof(user_name) FROM SnsTimeLine LIMIT 1").fetchone()[0]
        c.close()
        print(f".old 备份: 总{t} 她{her} user_name类型={ty}")
        if her > 0 and ty == 'text':
            shutil.copy2(old_db, out_db)
            print("已从 .old 恢复干净的明文库")
    except Exception as e:
        print(f".old 不可用: {e}")

# --- 2. 从加密库重新导出(正确类型) ---
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_relive2")
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir()
for name in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    s = sns_dir / name
    if s.exists(): shutil.copy2(s, tmp / name)

keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
enc = [v for k, v in keys.items() if 'sns' in k.lower()][0]['enc_key']

src = sqlcipher3.connect(str(tmp / 'sns.db'))
cur = src.cursor()
cur.execute("PRAGMA cipher_compatibility = 4")
cur.execute(f"PRAGMA key = \"x'{enc}'\"")
cur.execute("PRAGMA cipher_page_size = 4096")
cur.execute("PRAGMA kdf_iter = 256000")
cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
cur.execute("PRAGMA cipher_fast_kdf_iter = 2")

# 注意: 不设置 text_factory=bytes, 让 TEXT 原样返回 str

tmp_out = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_clean.db")
if tmp_out.exists(): tmp_out.unlink()
dst = sqlite3.connect(str(tmp_out))

tables = [t[0] for t in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
print(f"\n导出 {len(tables)} 张表:")
for t in tables:
    row = cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    if not row or not row[0]:
        continue
    ddl = row[0]
    if isinstance(ddl, bytes):
        ddl = ddl.decode('utf-8', 'replace')
    dst.execute(ddl)
    rows = cur.execute(f'SELECT * FROM "{t}"').fetchall()
    if rows:
        ph = ",".join(["?"] * len(rows[0]))
        dst.executemany(f'INSERT INTO "{t}" VALUES ({ph})', rows)
    print(f"  {t}: {len(rows)} 行")
dst.commit()
src.close()

# --- 3. 合入快照里多出来的行 ---
import gzip
SNAP = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\snapshots")
existing = set(r[0] for r in dst.execute("SELECT tid FROM SnsTimeLine").fetchall())
added = 0
for f in sorted(SNAP.glob("sns_rows_*.jsonl.gz")):
    try:
        with gzip.open(f, 'rt', encoding='utf-8') as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                tid = o.get("tid")
                if tid is None or tid in existing:
                    continue
                dst.execute(
                    "INSERT INTO SnsTimeLine (tid, user_name, content, pack_info_buf) VALUES (?,?,?,NULL)",
                    (tid, o.get("u", ""), o.get("c", "")))
                existing.add(tid)
                added += 1
    except Exception as e:
        print(f"  快照 {f.name} 读取失败: {e}")
dst.commit()
print(f"\n从快照补充 {added} 行")

# --- 4. 校验 ---
t2 = dst.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
h2 = dst.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
ty2 = dst.execute("SELECT typeof(user_name) FROM SnsTimeLine LIMIT 1").fetchone()[0]
dst.close()
print(f"最终库: 总 {t2} 行, 她的 {h2} 条, user_name类型={ty2}")

if t2 > 1000 and h2 > 0 and ty2 == 'text':
    shutil.copy2(tmp_out, out_db)
    print(f"✅ 已写入 {out_db}")
else:
    print("❌ 校验未通过, 未覆盖")

shutil.rmtree(tmp, ignore_errors=True)
try: tmp_out.unlink()
except Exception: pass
