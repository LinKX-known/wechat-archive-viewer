"""检查晚夜玉衡是否有被删除/隐藏的帖子,以及和原始加密DB对比"""
import sys, sqlite3, re, shutil
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3, json

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")

# Read from ORIGINAL encrypted db + WAL via sqlcipher3 (most complete view)
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_orig")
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
cur.execute("PRAGMA cipher_page_size = 4096"); cur.execute("PRAGMA kdf_iter = 256000")
cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512"); cur.execute("PRAGMA cipher_fast_kdf_iter = 2")

# Count her posts in original+wal
orig_count = cur.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
print(f"ORIGINAL encrypted DB (+WAL): {orig_count} posts by {wxid}")

# Compare with decrypted copy
dec_conn = sqlite3.connect(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
dec_conn.text_factory = bytes
dec_count = dec_conn.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
print(f"DECRYPTED copy: {dec_count} posts by {wxid}")

if orig_count > dec_count:
    print(f"\n*** DECRYPTION LOST {orig_count - dec_count} POSTS! ***")
    # Find which tids are in original but not decrypted
    orig_tids = set(r[0] for r in cur.execute("SELECT tid FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchall())
    dec_tids = set(r[0] for r in dec_conn.execute("SELECT tid FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchall())
    lost = orig_tids - dec_tids
    print(f"Lost tids: {len(lost)}")
    for tid in list(lost)[:10]:
        row = cur.execute("SELECT content FROM SnsTimeLine WHERE tid=?", (tid,)).fetchone()
        if row:
            c = row[0].decode('utf-8',errors='replace') if isinstance(row[0],bytes) else row[0]
            m = re.search(r"<createTime>(\d+)</createTime>", c)
            ct = int(m.group(1)) if m else 0
            ts = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M') if ct else '?'
            dm = re.search(r'<contentDesc>([\s\S]*?)</contentDesc>', c)
            desc = dm.group(1)[:50] if dm else ''
            print(f"  [{ts}] {desc}")

conn.close()
dec_conn.close()
shutil.rmtree(tmp, ignore_errors=True)
