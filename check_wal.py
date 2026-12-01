"""检查 WAL 文件中是否有额外的朋友圈数据"""
import sys, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

wxid = b'wxid_p3v8v0jx3ino21'
wal_file = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db-wal")

data = wal_file.read_bytes()
print(f"WAL size: {len(data)} bytes")

# Count occurrences of her wxid in WAL
occurrences = data.count(wxid)
print(f"Occurrences of {wxid.decode()} in WAL: {occurrences}")

# Also count in main db
db_file = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db")
db_data = db_file.read_bytes()
db_occ = db_data.count(wxid)
print(f"Occurrences in main sns.db: {db_occ}")

# The encrypted DB won't have plaintext wxids... unless WCDB stores some parts unencrypted
# Actually SQLCipher encrypts everything. If we find the wxid in plaintext, that's suspicious.
# Let's check if it appears at all (it shouldn't in encrypted data)
print(f"\nNote: In encrypted DB, wxid should NOT appear as plaintext.")
print(f"If found, those pages may be unencrypted or recently written headers.")

# Check decrypted version for comparison
dec_file = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
dec_data = dec_file.read_bytes()
dec_occ = dec_data.count(wxid)
print(f"Occurrences in decrypted sns.db: {dec_occ}")

# Try to force WAL checkpoint by opening with sqlite3 on a COPY
import shutil, sqlite3
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_sns_check")
if tmp.exists():
    shutil.rmtree(tmp)
tmp.mkdir()
for f in [db_file, wal_file]:
    if f.exists():
        shutil.copy2(f, tmp / f.name)
shm = db_file.parent / "sns.db-shm"
if shm.exists():
    shutil.copy2(shm, tmp / shm.name)

# Open the copy - sqlite will auto-checkpoint WAL into main db
conn = sqlite3.connect(str(tmp / "sns.db"))
try:
    # This is still encrypted, so it will fail. But let's see the error.
    conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()
    print("\nOpened directly (unexpected - not encrypted?)")
except Exception as e:
    print(f"\nDirect open failed (expected, encrypted): {str(e)[:80]}")
conn.close()

# Better approach: use wcdb-key-tool but FIRST merge WAL into main db via WeChat itself
# OR decrypt the WAL-containing copy. wcdb_key_tool reads from --db-dir which includes WAL files.
# Let's check: does the tool copy WAL? Look at its output dir structure
dec_dir = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns")
print(f"\nDecrypted dir contents:")
for f in dec_dir.iterdir():
    print(f"  {f.name}: {f.stat().st_size} bytes")

shutil.rmtree(tmp, ignore_errors=True)
