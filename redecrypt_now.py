"""直接从微信加密库重新解密(含WAL), 得到权威当前状态, 并写入 decrypted 目录"""
import sys, shutil, sqlite3, json, os
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

import sqlcipher3

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
out_db = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")

print(f"源: {sns_dir}")
for f in sorted(sns_dir.iterdir()):
    st = f.stat()
    print(f"  {f.name}: {st.st_size/1024/1024:.1f}MB  修改 {datetime.fromtimestamp(st.st_mtime):%H:%M:%S}")

# 1. 复制到临时目录(带 wal/shm)
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_relive")
if tmp.exists():
    shutil.rmtree(tmp)
tmp.mkdir()
for name in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    src = sns_dir / name
    if src.exists():
        shutil.copy2(src, tmp / name)
print(f"\n已复制 {len(list(tmp.iterdir()))} 个文件到临时目录")

# 2. 取密钥
keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
key_info = [v for k, v in keys.items() if 'sns' in k.lower()][0]
enc_key_hex = key_info['enc_key']

# 3. 用 sqlcipher3 打开(自动合并WAL)
src = sqlcipher3.connect(str(tmp / 'sns.db'))
cur = src.cursor()
cur.execute("PRAGMA cipher_compatibility = 4")
cur.execute(f"PRAGMA key = \"x'{enc_key_hex}'\"")
cur.execute("PRAGMA cipher_page_size = 4096")
cur.execute("PRAGMA kdf_iter = 256000")
cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
cur.execute("PRAGMA cipher_fast_kdf_iter = 2")

total = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
hers = 0
for (uname,) in cur.execute("SELECT user_name FROM SnsTimeLine").fetchall():
    u = uname.decode('utf-8', 'replace') if isinstance(uname, bytes) else uname
    if u == wxid:
        hers += 1
print(f"\n权威读取(含WAL): 总 {total} 行, 她的 {hers} 条")

# 4. 备份成明文库(完整导出)
tmp_out = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_relive_out.db")
if tmp_out.exists():
    tmp_out.unlink()
dst = sqlite3.connect(str(tmp_out))
try:
    src.backup(dst)
    print("backup() 导出成功")
except Exception as e:
    print(f"backup() 失败({e}), 改用行级复制...")
    dst.close()
    # 行级复制: 只导出我们需要的表
    dst = sqlite3.connect(str(tmp_out))
    src.text_factory = bytes

    def ds(v):
        return v.decode('utf-8', 'replace') if isinstance(v, bytes) else v

    tables = [ds(t[0]) for t in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    for t in tables:
        try:
            schema_row = cur.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
            if not schema_row or not schema_row[0]:
                continue
            ddl = ds(schema_row[0])
            if ddl.strip().upper().startswith('CREATE TABLE'):
                dst.execute(ddl)
            rows = cur.execute(f'SELECT * FROM "{t}"').fetchall()
            if rows:
                ph = ",".join(["?"] * len(rows[0]))
                dst.executemany(f'INSERT INTO "{t}" VALUES ({ph})', rows)
            print(f"  导出 {t}: {len(rows)} 行")
        except Exception as e2:
            print(f"  表 {t} 导出失败: {str(e2)[:60]}")
    dst.commit()

dst.close()
src.close()

# 5. 校验并写入 decrypted 目录
chk = sqlite3.connect(str(tmp_out))
t2 = chk.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
h2 = 0
for (uname,) in chk.execute("SELECT user_name FROM SnsTimeLine").fetchall():
    if uname == wxid:
        h2 += 1
chk.close()
print(f"\n导出库校验: 总 {t2} 行, 她的 {h2} 条")

if t2 >= 1000:
    out_db.parent.mkdir(parents=True, exist_ok=True)
    if out_db.exists():
        backup_old = out_db.with_suffix('.db.old')
        try:
            shutil.copy2(out_db, backup_old)
        except Exception:
            pass
    shutil.copy2(tmp_out, out_db)
    print(f"已更新: {out_db}")
else:
    print("导出结果异常, 未覆盖现有解密库")

shutil.rmtree(tmp, ignore_errors=True)
try:
    tmp_out.unlink()
except Exception:
    pass
