import sys, sqlite3, re, time
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

sns_db = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
conn = sqlite3.connect(str(sns_db))
conn.row_factory = sqlite3.Row

t0 = time.time()
rows = conn.execute("SELECT tid, user_name, content FROM SnsTimeLine ORDER BY tid DESC").fetchall()
print(f"Fetched {len(rows)} rows in {time.time()-t0:.1f}s")

# Simulate _preload_via_sql
all_tids = [r["tid"] for r in rows]
likes_map = {}
comments_map = {}

t1 = time.time()
batch_size = 500
for i in range(0, len(all_tids), batch_size):
    batch = all_tids[i:i+batch_size]
    placeholders = ",".join(["?"] * len(batch))
    try:
        msg_rows = conn.execute(f"""
            SELECT feed_id, type, from_username, from_nickname, content, create_time
            FROM SnsMessage_tmp3 WHERE feed_id IN ({placeholders}) AND del_status = 0
            ORDER BY create_time ASC
        """, batch).fetchall()
        for mr in msg_rows:
            fid = mr["feed_id"]
            if mr["type"] == 1:
                likes_map.setdefault(fid, []).append({"username": mr["from_username"], "nickname": mr["from_nickname"]})
            elif mr["type"] == 2:
                comments_map.setdefault(fid, []).append({
                    "username": mr["from_username"], "nickname": mr["from_nickname"],
                    "content": mr["content"] or "", "create_time": mr["create_time"],
                })
    except Exception as e:
        print(f"  Batch {i}-{i+len(batch)} ERROR: {e}")

print(f"Likes/comments loaded in {time.time()-t1:.1f}s: {sum(len(v) for v in likes_map.values())} likes, {sum(len(v) for v in comments_map.values())} comments")
conn.close()

# Now parse each row
t2 = time.time()
parsed = 0
errors = 0
videos = 0
for r in rows:
    try:
        content_xml = r["content"] or ""
        # Parse XML (simplified)
        has_video = 'snsvideodownload' in content_xml or '<type>6</type>' in content_xml
        if has_video:
            videos += 1
        parsed += 1
    except Exception as e:
        errors += 1
        if errors <= 3:
            print(f"  Parse error at row {parsed}: {e}")

print(f"Parsed {parsed} rows in {time.time()-t2:.1f}s, {errors} errors, {videos} videos")
