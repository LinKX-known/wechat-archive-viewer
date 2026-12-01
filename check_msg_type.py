import sys, shutil, sqlite3
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3, json

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_sc3")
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

# Break down SnsMessage_tmp3 by type for her involvement
print("=== SnsMessage_tmp3 involving 晚夜玉衡 (by type) ===")
print("type=1: likes(点赞), type=2: comments(评论)")
rows = cur.execute("""
    SELECT type, from_username, to_username, COUNT(*) as cnt
    FROM SnsMessage_tmp3
    WHERE from_username=? OR to_username=?
    GROUP BY type, CASE WHEN from_username=? THEN 'from_me' ELSE 'to_me' END
""", (wxid, wxid, wxid)).fetchall()
for t, fu, tu, cnt in rows:
    direction = "她发起" if fu == wxid else "发给她的"
    typ = {1:'点赞',2:'评论'}.get(t, f'type{t}')
    print(f"  {typ} ({direction}): {cnt}")

# Her own posts timeline - check the break flag entries (29 found earlier)
print("\n=== SnsUserTimeLineBreakFlagV2 for her (timeline segments) ===")
segs = cur.execute("""
    SELECT tid, break_flag FROM SnsUserTimeLineBreakFlagV2 WHERE user_name=? ORDER BY tid DESC
""", (wxid,)).fetchall()
print(f"  Segment markers: {len(segs)}")
for tid, bf in segs[:10]:
    print(f"    tid={tid} break_flag={bf}")

# Count her actual authored posts again precisely
own = cur.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
print(f"\nHer OWN authored posts in SnsTimeLine: {own}")

# Check: maybe some of her posts have user_name stored differently (with suffix?)
alt = cur.execute("""
    SELECT DISTINCT user_name FROM SnsTimeLine WHERE user_name LIKE ? LIMIT 10
""", ('%p3v8v0jx3ino21%',)).fetchall()
print(f"Variants of her username in SnsTimeLine: {[a[0] for a in alt]}")

conn.close()
shutil.rmtree(tmp, ignore_errors=True)
