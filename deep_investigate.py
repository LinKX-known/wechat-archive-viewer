"""彻底调查: 晚夜玉衡(wxid_p3v8v0jx3ino21)的朋友圈数据去向"""
import sys, sqlite3, re, os
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

wx_data = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5")
wxid = 'wxid_p3v8v0jx3ino21'

# === 1. Check WAL file (uncommitted data!) ===
print("=== 1. SNS DB files ===")
sns_dir = wx_data / "db_storage" / "sns"
for f in sorted(sns_dir.iterdir()):
    print(f"  {f.name}: {f.stat().st_size/1024/1024:.1f}MB, modified {datetime.fromtimestamp(f.stat().st_mtime)}")

# The -wal file may contain recent writes not yet in main .db!
wal_file = sns_dir / "sns.db-wal"
if wal_file.exists():
    print(f"\n  WAL file exists: {wal_file.stat().st_size} bytes")
    print("  This means there's uncommitted data in the WAL!")

# === 2. Read the ORIGINAL encrypted db WITH WAL using SQLCipher ===
# We need to open it properly with the key AND include WAL
print("\n=== 2. Reading original DB with SQLCipher (includes WAL) ===")

# Get the key for sns.db
keys_file = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
import json
keys = json.loads(keys_file.read_text())
sns_key_entry = None
for k, v in keys.items():
    if 'sns' in k.lower():
        print(f"  Key entry: {k}")
        sns_key_entry = v

if isinstance(sns_key_entry, dict):
    enc_key = sns_key_entry.get('enc_key', '')
    salt = sns_key_entry.get('salt', '')
    passphrase_hex = enc_key + salt
else:
    passphrase_hex = str(sns_key_entry)

print(f"  Passphrase hex length: {len(passphrase_hex) if passphrase_hex else 0}")

# Use sqlcipher readonly dll from Alpha? No - use pysqlcipher or manual
# Actually wcdb-key-tool already decrypts. Let's check its output location
decrypted_sns = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")

conn = sqlite3.connect(str(decrypted_sns))
count = conn.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
print(f"\n  Decrypted DB: {count} posts by {wxid}, total {total}")

# Check all tables that might have her posts
tables = [t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f"  Tables: {tables}")
conn.close()

# === 3. Re-decrypt with WAL included ===
# Copy db+wal+shm to temp dir and decrypt fresh
print("\n=== 3. Fresh decrypt including WAL ===")
import shutil, subprocess
tmp_dir = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_sns_copy")
if tmp_dir.exists():
    shutil.rmtree(tmp_dir)
tmp_dir.mkdir()

# Copy all sns db files
for f in sns_dir.iterdir():
    shutil.copy2(f, tmp_dir / f.name)
print(f"  Copied {len(list(tmp_dir.iterdir()))} files")

# Now run wcdb-key-tool on this copy... but it needs the same structure
# Instead, let's directly decrypt using the key with sqlcipher via python
try:
    import sqlcipher3
    has_sqlcipher = True
except ImportError:
    has_sqlcipher = False
    print("  sqlcipher3 not available, trying manual approach")

if not has_sqlcipher:
    # Manual: use the raw key from all_keys.json to decrypt pages
    # Simpler: just re-run wcdb-key-tool extract which handles WAL
    result = subprocess.run(
        ["python", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\wcdb_key_tool_windows.py",
         "extract", "--db-dir", str(sns_dir), "--decrypt"],
        capture_output=True, timeout=120,
        cwd=r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print(f"  Re-decrypt exit: {result.returncode}")

    conn2 = sqlite3.connect(str(decrypted_sns))
    count2 = conn2.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (wxid,)).fetchone()[0]
    total2 = conn2.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    print(f"  After re-decrypt: {count2} posts by {wxid}, total {total2}")

    # List ALL her post times
    rows = conn2.execute("""
        SELECT tid, content FROM SnsTimeLine WHERE user_name=? ORDER BY tid DESC
    """, (wxid,)).fetchall()
    times = []
    for tid, content in rows:
        c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
        m = re.search(r"<createTime>(\d+)</createTime>", c)
        if m:
            times.append(int(m.group(1)))
    times.sort(reverse=True)
    print(f"\n  Her posts ({len(times)}): newest first")
    for t in times[:10]:
        print(f"    {datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M')}")
    if len(times) > 10:
        print(f"    ... oldest: {datetime.fromtimestamp(times[-1]).strftime('%Y-%m-%d')}")
    conn2.close()

# === 4. Check other accounts' counts for comparison ===
print("\n=== 4. Other heavy posters count check ===")
conn3 = sqlite3.connect(str(decrypted_sns))
top = conn3.execute("""
    SELECT user_name, COUNT(*) as cnt FROM SnsTimeLine
    GROUP BY user_name HAVING cnt > 40 ORDER BY cnt DESC LIMIT 15
""").fetchall()
for u, c in top:
    print(f"  {u}: {c}")
conn3.close()

# === 5. Search entire decrypted DB for any trace of missing posts ===
print("\n=== 5. Searching for deleted/hidden posts ===")
conn4 = sqlite3.connect(str(decrypted_sns))
# Check SnsUserTimeLineBreakFlagV2 - per-user timeline markers
rows = conn4.execute(
    "SELECT * FROM SnsUserTimeLineBreakFlagV2 WHERE user_name=?", (wxid,)
).fetchall()
print(f"  SnsUserTimeLineBreakFlagV2 entries for her: {len(rows)}")
for r in rows:
    print(f"    {tuple(x.decode('utf-8',errors='replace') if isinstance(x,bytes) else x for x in r)}")

# Check SnsIgnoredDataItem
ignored = conn4.execute("SELECT COUNT(*) FROM SnsIgnoredDataItem").fetchone()[0]
print(f"  SnsIgnoredDataItem: {ignored} rows")

# Check SnsErrorMessage
errs = conn4.execute("SELECT COUNT(*) FROM SnsErrorMessage").fetchone()[0]
print(f"  SnsErrorMessage: {errs} rows")
conn4.close()

# Cleanup
shutil.rmtree(tmp_dir, ignore_errors=True)
