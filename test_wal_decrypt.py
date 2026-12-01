import sys, json, sqlite3, os
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')

from app.services.wal_decrypt import decrypt_database_with_wal

wxid = 'wxid_p3v8v0jx3ino21'
sns_db = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db")
out_db = Path(r"C:\Users\c1135\Desktop\WECHAT\sns_wal_decrypted.db")

# Get key
keys_file = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
keys = json.loads(keys_file.read_text())
key_info = None
for k, v in keys.items():
    if 'sns' in k.lower() and 'package' not in k.lower():
        key_info = v
        break

print(f"Key entry type: {type(key_info)}")
if isinstance(key_info, dict):
    enc_key = bytes.fromhex(key_info.get('enc_key', ''))
else:
    # Might be just the hex string or "rel -> {meta}"
    print(f"Value: {str(key_info)[:200]}")
    sys.exit(1)

print(f"enc_key length: {len(enc_key)}")

stats = decrypt_database_with_wal(str(sns_db), str(out_db), enc_key)
print(f"Decrypt stats: {stats}")

conn = sqlite3.connect(str(out_db))
try:
    total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    zhang = conn.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
    print(f"\nWith WAL merged:")
    print(f"  Total posts: {total}")
    print(f"  {wxid} posts: {zhang}")

    if zhang > 50:
        print(f"  *** RECOVERED! Was 50, now {zhang} ***")
except Exception as e:
    print(f"Query error: {e}")
conn.close()
