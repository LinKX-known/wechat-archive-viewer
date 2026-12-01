"""逐条对比: 数据库里张瑜倩两账号的帖子 vs API返回的帖子,找出丢失内容"""
import sys, sqlite3, re, json, urllib.request
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

wxids = ['wxid_dgcwvqv9jbxe19', 'wxid_p3v8v0jx3ino21']
labels = {'wxid_dgcwvqv9jbxe19': 'Delayney-', 'wxid_p3v8v0jx3ino21': '晚夜玉衡'}
decrypted_sns = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")

# 1. Read ALL her posts directly from decrypted DB (ground truth)
conn = sqlite3.connect(str(decrypted_sns))
conn.text_factory = bytes
db_posts = {}  # wxid -> list of (tid, time, text_preview)
for wxid in wxids:
    rows = conn.execute(
        "SELECT tid, content FROM SnsTimeLine WHERE user_name=? ORDER BY tid DESC",
        (wxid,)
    ).fetchall()
    items = []
    for tid, content in rows:
        c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else content
        m = re.search(r"<createTime>(\d+)</createTime>", c)
        ct = int(m.group(1)) if m else 0
        dm = re.search(r'<contentDesc><!\[CDATA\[([\s\S]*?)\]\]></contentDesc>', c)
        if not dm:
            dm = re.search(r'<contentDesc>([^<]*)</contentDesc>', c)
        desc = dm.group(1)[:60] if dm else ''
        img_count = len(re.findall(r'<media>', c))
        items.append((tid, ct, desc, img_count))
    db_posts[wxid] = items
conn.close()

print("=" * 70)
print("DATABASE GROUND TRUTH (decrypted sns.db)")
print("=" * 70)
for wxid in wxids:
    print(f"\n{labels[wxid]} ({wxid}): {len(db_posts[wxid])} posts")
    for tid, ct, desc, imgs in db_posts[wxid][:8]:
        ts = datetime.fromtimestamp(ct).strftime('%m-%d %H:%M') if ct else '?'
        print(f"  [{ts}] imgs={imgs} | {desc}")

# 2. Get via API and compare
print("\n" + "=" * 70)
print("API RESPONSE")
print("=" * 70)
for wxid in wxids:
    try:
        r = urllib.request.urlopen(f'http://127.0.0.1:8000/api/moments?limit=500&username={wxid}', timeout=20)
        api_moments = json.loads(r.read())
        print(f"\n{labels[wxid]}: API returns {len(api_moments)} moments")

        # Compare with DB
        db_tids = set(t[0] for t in db_posts[wxid])
        api_tids = set(m['tid'] for m in api_moments)
        missing = db_tids - api_tids
        extra = api_tids - db_tids
        print(f"  DB count: {len(db_tids)}, API count: {len(api_tids)}")
        print(f"  Missing from API: {len(missing)}")
        print(f"  Extra in API: {len(extra)}")

        # Show first few API posts to check content matches
        for m in api_moments[:5]:
            ts = datetime.fromtimestamp(m['create_time']).strftime('%m-%d %H:%M') if m.get('create_time') else '?'
            print(f"  [{ts}] imgs={len(m.get('images',[]))} | {(m.get('text') or '')[:50]}")
    except Exception as e:
        print(f"\n{labels[wxid]}: API ERROR: {e}")
