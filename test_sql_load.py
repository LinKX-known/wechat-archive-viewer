import sys, sqlite3, re, time
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

sns_db = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
conn = sqlite3.connect(str(sns_db))

t0 = time.time()
rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine ORDER BY tid DESC").fetchall()
print(f"Fetched {len(rows)} rows in {time.time()-t0:.1f}s")

# Try parsing each row
errors = 0
videos_found = 0
for i, (tid, uname, content) in enumerate(rows):
    try:
        if isinstance(content, bytes):
            content = content.decode('utf-8', errors='replace')
        # Check for video
        if 'snsvideodownload' in content or '<type>6</type>' in content:
            videos_found += 1
            if videos_found <= 3:
                print(f"  Row {i}: VIDEO found (tid={tid})")
    except Exception as e:
        errors += 1
        if errors <= 5:
            print(f"  Row {i}: ERROR {e}")

print(f"\nTotal: {len(rows)} rows, {errors} errors, {videos_found} with videos")
conn.close()
