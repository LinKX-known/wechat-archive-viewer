"""稳定性全面审计 - 找出所有根因"""
import sys, sqlite3, re, json, shutil, time
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

wxid_zhang = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
decrypted_sns = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")

# === A. Check if sync decrypt CORRUPTED the decrypted db ===
print("=" * 70)
print("A. 解密DB完整性检查 (是否被同步损坏)")
print("=" * 70)
print(f"Decrypted sns.db size: {decrypted_sns.stat().st_size} bytes")
print(f"Original sns.db size:  {(sns_dir/'sns.db').stat().st_size} bytes")
print(f"Decrypted modified:    {datetime.fromtimestamp(decrypted_sns.stat().st_mtime)}")
print(f"Original modified:     {datetime.fromtimestamp((sns_dir/'sns.db').stat().st_mtime)}")

conn = sqlite3.connect(str(decrypted_sns))
try:
    # Integrity check
    integ = conn.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"\nIntegrity check: {integ}")

    total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    print(f"Total posts: {total}")

    # Time distribution by month
    rows = conn.execute("SELECT tid, content FROM SnsTimeLine").fetchall()
    from collections import Counter
    months = Counter()
    for tid, content in rows:
        c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
        m = re.search(r"<createTime>(\d+)</createTime>", c)
        if m:
            dt = datetime.fromtimestamp(int(m.group(1)))
            months[f"{dt.year}-{dt.month:02d}"] += 1
    print(f"\nPosts by month (recent 12):")
    for ym in sorted(months.keys(), reverse=True)[:12]:
        print(f"  {ym}: {months[ym]}")

    # Check May specifically
    may_count = sum(v for k,v in months.items() if k == '2026-05')
    print(f"\n*** 2026-05 posts: {may_count} ***")

    # Zhang's posts by month
    zhang_rows = conn.execute("SELECT content FROM SnsTimeLine WHERE user_name=?", (wxid_zhang,)).fetchall()
    zhang_months = Counter()
    for (content,) in zhang_rows:
        c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
        m = re.search(r"<createTime>(\d+)</createTime>", c)
        if m:
            dt = datetime.fromtimestamp(int(m.group(1)))
            zhang_months[f"{dt.year}-{dt.month:02d}"] += 1
    print(f"\n张瑜倩(晚夜玉衡) posts by month:")
    for ym in sorted(zhang_months.keys(), reverse=True):
        print(f"  {ym}: {zhang_months[ym]}")

except Exception as e:
    print(f"ERROR reading decrypted DB: {e}")
    import traceback; traceback.print_exc()
conn.close()

# === B. Compare with a FRESH decryption to detect corruption ===
print("\n" + "=" * 70)
print("B. 新鲜解密对比 (检测当前副本是否损坏)")
print("=" * 70)
fresh_copy = Path(r"C:\Users\c1135\Desktop\WECHAT\fresh_sns.db")
if fresh_copy.exists(): fresh_copy.unlink()

# Copy original + wal and decrypt fresh
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_fresh")
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir()
for name in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    src = sns_dir / name
    if src.exists(): shutil.copy2(src, tmp / name)

try:
    import sqlcipher3
    keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
    key_info = [v for k,v in keys.items() if 'sns' in k.lower()][0]
    oconn = sqlcipher3.connect(str(tmp/'sns.db'))
    ocur = oconn.cursor()
    ocur.execute("PRAGMA cipher_compatibility = 4")
    ocur.execute(f"PRAGMA key = \"x'{key_info['enc_key']}'\"")
    ocur.execute("PRAGMA cipher_page_size = 4096"); ocur.execute("PRAGMA kdf_iter = 256000")
    ocur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512"); ocur.execute("PRAGMA cipher_fast_kdf_iter = 2")

    orig_total = ocur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    orig_may = ocur.execute("""
        SELECT COUNT(*) FROM SnsTimeLine
        WHERE CAST(SUBSTR(CAST(content AS TEXT), INSTR(CAST(content AS TEXT), '<createTime>')+12, 10) AS INTEGER) >= 1746057600
          AND CAST(SUBSTR(CAST(content AS TEXT), INSTR(CAST(content AS TEXT), '<createTime>')+12, 10) AS INTEGER) < 1748736000
    """).fetchone()[0] if False else "?"

    # Count May 2026 via python iteration
    all_rows = ocur.execute("SELECT content FROM SnsTimeLine").fetchall()
    may_posts = 0
    for (content,) in all_rows:
        c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
        m = re.search(r"<createTime>(\d+)</createTime>", c)
        if m:
            ts = int(m.group(1))
            if 1746057600 <= ts < 1748736000:  # May 2026
                may_posts += 1
    print(f"ORIGINAL (+WAL) total: {orig_total}")
    print(f"ORIGINAL May 2026 posts: {may_posts}")
    oconn.close()
except Exception as e:
    print(f"Fresh decrypt error: {e}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# === C. Image cache health ===
print("\n" + "=" * 70)
print("C. 图片缓存健康检查")
print("=" * 70)
cache_dir = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\image_cache")
if cache_dir.exists():
    files = list(cache_dir.rglob("*"))
    img_files = [f for f in files if f.is_file()]
    total_sz = sum(f.stat().st_size for f in img_files)
    print(f"Cached media files: {len(img_files)}, total {total_sz/1024/1024:.1f}MB")
    # Sample a few to verify they're valid images
    valid = 0
    invalid = 0
    for f in img_files[:20]:
        d = f.read_bytes()[:4]
        if d[:2] == b'\xff\xd8' or d[:4] == b'\x89PNG':
            valid += 1
        else:
            invalid += 1
    print(f"Sample check (first 20): {valid} valid images, {invalid} invalid/corrupt")

# Keys file
keys_file = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\image_keys.json")
print(f"\nimage_keys.json exists: {keys_file.exists()}")
if keys_file.exists():
    print(f"  Content: {keys_file.read_text().strip()}")
