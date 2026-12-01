"""调查 hardlink.db 和朋友圈图片映射关系"""
import sys, sqlite3, re, os, hashlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

decrypted = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
wx_data = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5")

# 1. Check if hardlink.db was decrypted
print("=== 1. hardlink.db status ===")
hl_decrypted = decrypted / "hardlink" / "hardlink.db"
hl_original = wx_data / "db_storage" / "hardlink" / "hardlink.db"
print(f"  Decrypted: {hl_decrypted.exists()} ({hl_decrypted.stat().st_size if hl_decrypted.exists() else 0} bytes)")
print(f"  Original:  {hl_original.exists()} ({hl_original.stat().st_size if hl_original.exists() else 0} bytes)")

if hl_decrypted.exists():
    try:
        conn = sqlite3.connect(str(hl_decrypted))
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        print(f"  Tables: {[t[0] for t in tables]}")
        for t in tables:
            count = conn.execute(f'SELECT COUNT(*) FROM "{t[0]}"').fetchone()[0]
            cols = conn.execute(f'PRAGMA table_info("{t[0]}")').fetchall()
            print(f"    {t[0]}: {count} rows, cols={[c[1] for c in cols]}")
            if count > 0 and count < 100:
                rows = conn.execute(f'SELECT * FROM "{t[0]}" LIMIT 3').fetchall()
                for r in rows:
                    vals = []
                    for v in r:
                        if isinstance(v, bytes):
                            vals.append(f'<bytes:{len(v)}>')
                        elif isinstance(v, str) and len(v) > 60:
                            vals.append(v[:60]+'...')
                        else:
                            vals.append(str(v))
                    print(f"      {', '.join(vals)[:200]}")
        conn.close()
    except Exception as e:
        print(f"  Cannot read decrypted hardlink.db: {e}")
        # Try reading original (might be unencrypted or different encryption)
        try:
            conn = sqlite3.connect(str(hl_original))
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            print(f"  Original tables: {[t[0] for t in tables]}")
            conn.close()
        except Exception as e2:
            print(f"  Original also unreadable: {e2}")

# 2. Check message_resource.db for media references
print("\n=== 2. message_resource.db ===")
mr_db = decrypted / "message" / "message_resource.db"
if mr_db.exists():
    conn = sqlite3.connect(str(mr_db))
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print(f"  Tables: {[t[0] for t in tables]}")
    for t in tables[:5]:
        count = conn.execute(f'SELECT COUNT(*) FROM "{t[0]}"').fetchone()[0]
        cols = conn.execute(f'PRAGMA table_info("{t[0]}")').fetchall()
        print(f"    {t[0]}: {count} rows, cols={[c[1] for c in cols][:8]}")
        if count > 0:
            rows = conn.execute(f'SELECT * FROM "{t[0]}" LIMIT 2').fetchall()
            for r in rows:
                vals = []
                for v in r:
                    if isinstance(v, bytes):
                        vals.append(f'<bytes:{len(v)}>')
                    elif isinstance(v, str) and len(v) > 80:
                        vals.append(v[:80]+'...')
                    else:
                        vals.append(str(v))
                print(f"      {', '.join(vals)[:250]}")
    conn.close()

# 3. Analyze朋友圈 XML md5 attributes vs local cache files
print("\n=== 3. CDN md5 vs local cache analysis ===")
sns_db = decrypted / "sns" / "sns.db"
conn = sqlite3.connect(str(sns_db))
rows = conn.execute("""
    SELECT content FROM SnsTimeLine
    WHERE content LIKE '%md5=%' AND content LIKE '%qpic.cn%'
    ORDER BY tid DESC LIMIT 20
""").fetchall()
conn.close()

cdn_md5s = set()
for (content,) in rows:
    md5s = re.findall(r'md5="([a-f0-9]{32})"', content)
    cdn_md5s.update(md5s)

print(f"  Unique CDN md5 values from 20 posts: {len(cdn_md5s)}")

# Build local cache index
local_files = {}
for month_dir in sorted(wx_data.glob("cache/*/Sns/Img")):
    for f in month_dir.rglob("*"):
        if f.is_file():
            local_files[f.name] = str(f)

print(f"  Local cache files: {len(local_files)}")

# Try matching
matched = 0
for md5 in list(cdn_md5s)[:10]:
    # Direct match
    if md5 in local_files:
        print(f"  DIRECT: {md5} -> {local_files[md5]}")
        matched += 1
        continue
    # First 30 chars
    if md5[:30] in local_files:
        print(f"  FIRST30: {md5[:30]} -> {local_files[md5[:30]]}")
        matched += 1
        continue
    # MD5 of md5
    md5_of_md5 = hashlib.md5(md5.encode()).hexdigest()
    if md5_of_md5 in local_files:
        print(f"  MD5(MD5): {md5_of_md5} -> {local_files[md5_of_md5]}")
        matched += 1
        continue
    if md5_of_md5[:30] in local_files:
        print(f"  MD5(MD5)[:30]: {md5_of_md5[:30]} -> {local_files[md5_of_md5[:30]]}")
        matched += 1
        continue
    print(f"  NO MATCH: {md5}")

print(f"\n  Matched: {matched}/10")

# 4. Check if there's a mapping in the encrypted sns.db itself
# The pack_info_buf column might contain mapping info
print("\n=== 4. pack_info_buf analysis ===")
conn = sqlite3.connect(str(sns_db))
rows = conn.execute("""
    SELECT tid, user_name, pack_info_buf FROM SnsTimeLine
    WHERE pack_info_buf IS NOT NULL AND pack_info_buf != ''
    ORDER BY tid DESC LIMIT 5
""").fetchall()
conn.close()
print(f"  Rows with pack_info_buf: {len(rows)}")
for tid, uname, buf in rows[:3]:
    if isinstance(buf, bytes):
        print(f"  tid={tid}: <bytes:{len(buf)}> hex={buf[:40].hex()}")
    else:
        print(f"  tid={tid}: {str(buf)[:100]}")
