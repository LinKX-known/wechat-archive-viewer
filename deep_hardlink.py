"""深入分析 hardlink.db 的 image_hardlink_info_v4 表"""
import sys, sqlite3, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

decrypted = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
wx_data = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5")

conn = sqlite3.connect(str(decrypted / "hardlink" / "hardlink.db"))
conn.row_factory = sqlite3.Row

# 1. Sample rows from image_hardlink_info_v4
print("=== image_hardlink_info_v4 samples ===")
rows = conn.execute("SELECT * FROM image_hardlink_info_v4 LIMIT 10").fetchall()
for r in rows:
    print(f"  md5={r['md5']}, file_name={r['file_name']}, dir1={r['dir1']}, dir2={r['dir2']}, size={r['file_size']}, extra_buffer={repr(r['extra_buffer'])[:60] if r['extra_buffer'] else 'None'}")

# 2. Check dir2id mapping
print("\n=== dir2id samples ===")
dirs = conn.execute("SELECT rowid, username FROM dir2id LIMIT 10").fetchall()
for d in dirs:
    print(f"  rowid={d[0]}, username={d[1]}")

# 3. Try to reconstruct a file path
print("\n=== Path reconstruction test ===")
row = conn.execute("SELECT * FROM image_hardlink_info_v4 LIMIT 1").fetchone()
if row:
    dir1_name = conn.execute("SELECT username FROM dir2id WHERE rowid=?", (row['dir1'],)).fetchone()
    dir2_name = conn.execute("SELECT username FROM dir2id WHERE rowid=?", (row['dir2'],)).fetchone()
    if dir1_name and dir2_name:
        path = f"msg/attach/{dir1_name[0]}/{dir2_name[0]}/Img/{row['file_name']}"
        full_path = wx_data / path
        print(f"  Reconstructed: {path}")
        print(f"  Exists: {full_path.exists()}")
        if full_path.exists():
            print(f"  Size: {full_path.stat().st_size}")

# 4. Now the KEY question: can we match朋友圈 CDN md5 to hardlink entries?
print("\n=== Matching朋友圈 CDN md5 to hardlink.md5 ===")
sns_conn = sqlite3.connect(str(decrypted / "sns" / "sns.db"))
sns_rows = sns_conn.execute("""
    SELECT content FROM SnsTimeLine
    WHERE content LIKE '%md5=%' AND content LIKE '%qpic.cn%'
    ORDER BY tid DESC LIMIT 50
""").fetchall()
sns_conn.close()

cdn_md5s = set()
for (content,) in sns_rows:
    md5s = re.findall(r'md5="([a-f0-9]{32})"', content)
    cdn_md5s.update(md5s)

print(f"  CDN md5 count: {len(cdn_md5s)}")

# Get all hardlink md5s
hl_md5s = set()
for r in conn.execute("SELECT md5 FROM image_hardlink_info_v4").fetchall():
    hl_md5s.add(r[0])
print(f"  Hardlink md5 count: {len(hl_md5s)}")

# Check overlap
overlap = cdn_md5s & hl_md5s
print(f"  Overlap: {len(overlap)}")
if overlap:
    for m in list(overlap)[:5]:
        row = conn.execute("SELECT * FROM image_hardlink_info_v4 WHERE md5=?", (m,)).fetchone()
        print(f"    {m} -> file_name={row['file_name']}, dir1={row['dir1']}, dir2={row['dir2']}")

# 5. Check if朋友圈 md5 matches hardlink md5_hash instead
print("\n=== Matching CDN md5 to hardlink.md5_hash ===")
hl_hashes = {}
for r in conn.execute("SELECT md5_hash, md5, file_name FROM image_hardlink_info_v4").fetchall():
    hl_hashes[r[0]] = (r[1], r[2])

overlap2 = cdn_md5s & set(hl_hashes.keys())
print(f"  Overlap with md5_hash: {len(overlap2)}")

# 6. Maybe the mapping is through the SNS cache files themselves
# Let's check if any hardlink file_name matches local SNS cache filenames
print("\n=== hardlink file_name vs SNS cache filenames ===")
sns_cache_names = set()
for month_dir in wx_data.glob("cache/*/Sns/Img"):
    for f in month_dir.rglob("*"):
        if f.is_file():
            sns_cache_names.add(f.name)

hl_filenames = set()
for r in conn.execute("SELECT file_name FROM image_hardlink_info_v4").fetchall():
    hl_filenames.add(r[0])

overlap3 = sns_cache_names & hl_filenames
print(f"  SNS cache files: {len(sns_cache_names)}")
print(f"  Hardlink filenames: {len(hl_filenames)}")
print(f"  Overlap: {len(overlap3)}")
if overlap3:
    for name in list(overlap3)[:5]:
        print(f"    {name}")

conn.close()
