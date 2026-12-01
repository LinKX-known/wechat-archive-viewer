"""用 sqlcipher3 直接打开加密DB(自动合并WAL), 导出明文"""
import sys, shutil, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

import sqlcipher3

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\xid_61tq2ot2i6q622_8fe5\db_storage\sns".replace('xid_','wxid_'))
# Fix path
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")

# Copy db + wal + shm to temp so we don't disturb the live WeChat files
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_sc")
if tmp.exists():
    shutil.rmtree(tmp)
tmp.mkdir()
for name in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    src = sns_dir / name
    if src.exists():
        shutil.copy2(src, tmp / name)

enc_db = tmp / 'sns.db'
key_file = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
import json
keys = json.loads(key_file.read_text())
key_info = [v for k, v in keys.items() if 'sns' in k.lower()][0]
raw_key_hex = key_info['enc_key']  # 64 hex = 32 byte raw key

conn = sqlcipher3.connect(str(enc_db))
cur = conn.cursor()
# SQLCipher 4 params: page_size=4096, kdf_iter=256000, hmac=sha512, fast_kdf=2
cur.execute("PRAGMA cipher_compatibility = 4")
# Use raw key (X'...' format) to skip PBKDF2 since wcdb-key-tool gives derived enc_key
cur.execute(f"PRAGMA key = \"x'{raw_key_hex}'\"")
cur.execute("PRAGMA cipher_page_size = 4096")
cur.execute("PRAGMA kdf_iter = 256000")
cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
cur.execute("PRAGMA cipher_fast_kdf_iter = 2")

try:
    total = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    zhang = cur.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
    print(f"=== With WAL merged via sqlcipher3 ===")
    print(f"  Total posts: {total}")
    print(f"  {wxid}: {zhang} posts")
    if zhang > 50:
        print(f"  *** RECOVERED! Was 50, now {zhang} ***")
except Exception as e:
    print(f"Query failed: {e}")
    print("Trying alternate key derivation...")
    # Maybe need passphrase form instead of raw key
    conn.close()
    conn = sqlcipher3.connect(str(enc_db))
    cur = conn.cursor()
    cur.execute("PRAGMA cipher_compatibility = 4")
    cur.execute(f"PRAGMA key = \"x'{raw_key_hex}{key_info.get('salt','')[:0]}\"")
    try:
        total = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        zhang = cur.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
        print(f"  Alt: total={total}, zhang={zhang}")
    except Exception as e2:
        print(f"  Alt also failed: {e2}")

conn.close()
shutil.rmtree(tmp, ignore_errors=True)
