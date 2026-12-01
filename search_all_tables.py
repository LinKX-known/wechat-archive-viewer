import sys, shutil, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3, json

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")

tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_sc2")
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir()
for name in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    src = sns_dir / name
    if src.exists(): shutil.copy2(src, tmp / name)

keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
key_info = [v for k,v in keys.items() if 'sns' in k.lower()][0]

conn = sqlcipher3.connect(str(tmp/'sns.db'))
cur = conn.cursor()
cur.execute("PRAGMA cipher_compatibility = 4")
cur.execute(f"PRAGMA key = \"x'{key_info['enc_key']}'\"")
cur.execute("PRAGMA cipher_page_size = 4096")
cur.execute("PRAGMA kdf_iter = 256000")
cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
cur.execute("PRAGMA cipher_fast_kdf_iter = 2")

# List all tables and count rows containing her wxid
tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f"All tables ({len(tables)}):")
for t in tables:
    try:
        cnt = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        # Search each text column for her wxid
        cols = [c[1] for c in cur.execute(f'PRAGMA table_info("{t}")').fetchall()]
        hits = 0
        for col in cols:
            try:
                h = cur.execute(f'SELECT COUNT(*) FROM "{t}" WHERE CAST("{col}" AS TEXT) LIKE ?', (f'%{wxid}%',)).fetchone()[0]
                hits += h
            except Exception:
                pass
        print(f"  {t}: {cnt} rows, contains {wxid}: {hits}")
    except Exception as e:
        print(f"  {t}: error {e}")

# Also check SnsMessage_tmp3 for her posts referenced by feed_id
try:
    msgs = cur.execute("SELECT COUNT(*) FROM SnsMessage_tmp3 WHERE from_username=? OR to_username=?", (wxid, wxid)).fetchone()[0]
    print(f"\nSnsMessage_tmp3 entries involving her: {msgs}")
except Exception as e:
    print(f"SnsMessage error: {e}")

conn.close()
shutil.rmtree(tmp, ignore_errors=True)
