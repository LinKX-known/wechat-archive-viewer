"""深入分析 sns.db 完整结构"""
import sqlite3, json, re, sys

sys.stdout.reconfigure(encoding='utf-8')

conn = sqlite3.connect(r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db')
cur = conn.cursor()

# 1. All tables and their schemas
print("=" * 60)
print("ALL TABLES AND SCHEMAS")
print("=" * 60)
tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
for t in tables:
    cols = cur.execute(f'PRAGMA table_info("{t[0]}")').fetchall()
    count = cur.execute(f'SELECT COUNT(*) FROM "{t[0]}"').fetchone()[0]
    print(f"\n{t[0]} ({count} rows): {[c[1] + '(' + c[2] + ')' for c in cols]}")

# 2. Sample SnsTimeLine - full XML content analysis
print("\n" + "=" * 60)
print("SNS TIMELINE SAMPLE (full XML parse)")
print("=" * 60)
rows = cur.execute("SELECT tid, user_name, content FROM SnsTimeLine ORDER BY tid DESC LIMIT 5").fetchall()
for i, (tid, uname, content) in enumerate(rows):
    print(f"\n--- Post {i+1} (tid={tid}, user={uname}) ---")
    if not content:
        print("  (empty)")
        continue

    # Extract key fields from XML
    def xml_get(tag, xml):
        m = re.search(rf'<{tag}><!\[CDATA\[([\s\S]*?)\]\]></{tag}>', xml)
        if not m:
            m = re.search(rf'<{tag}>([\s\S]*?)</{tag}>', xml)
        return m.group(1).strip() if m else None

    def xml_get_attr(tag, attr, xml):
        m = re.search(rf'<{tag}[^>]*{attr}="([^"]*)"', xml)
        return m.group(1) if m else None

    create_time = xml_get('createTime', content)
    desc = xml_get('contentDesc', content)
    print(f"  createTime: {create_time}")
    print(f"  contentDesc: {desc[:100] if desc else '(none)'}...")

    # Images/media
    media_urls = re.findall(r'<url><!\[CDATA\[(https?://[^\]]+)\]\]></url>', content)
    thumb_urls = re.findall(r'<thumb><!\[CDATA\[(https?://[^\]]+)\]\]></thumb>', content)
    print(f"  media URLs: {len(media_urls)}")
    for u in media_urls[:3]:
        print(f"    {u[:100]}")
    print(f"  thumb URLs: {len(thumb_urls)}")

    # Location
    loc = xml_get_attr('location', 'poiName', content)
    if loc:
        print(f"  location: {loc}")

    # Comments section
    comments = re.findall(r'<comment>([\s\S]*?)</comment>', content)
    print(f"  comments: {len(comments)}")
    for c in comments[:3]:
        cu = re.search(r'<username>([\s\S]*?)</username>', c)
        ct = re.search(r'<content>([\s\S]*?)</content>', c)
        cn = re.search(r'<nickname>([\s\S]*?)</nickname>', c)
        print(f"    [{cn.group(1) if cn else '?'}] {ct.group(1)[:60] if ct else '?'}")

    # Likes/praise section
    likes = re.findall(r'<like>([\s\S]*?)</like>', content)
    # Also check for <praise> or <PraiseUser>
    praise_users = re.findall(r'<PraiseUser>([\s\S]*?)</PraiseUser>', content)
    like_users = re.findall(r'<username>([\s\S]*?)</username>', ' '.join(praise_users))
    print(f"  likes: {len(like_users)} users")
    for u in like_users[:5]:
        print(f"    {u}")

    # Show raw XML structure (truncated) for first post only
    if i == 0:
        print(f"\n  RAW XML (first 2000 chars):")
        print(f"  {content[:2000]}")

# 3. Check SnsMessage_tmp3 (notifications about likes/comments)
print("\n" + "=" * 60)
print("SNS MESSAGES (notifications)")
print("=" * 60)
try:
    rows = cur.execute("SELECT * FROM SnsMessage_tmp3 ORDER BY create_time DESC LIMIT 5").fetchall()
    cols = [d[0] for d in cur.description]
    print(f"Columns: {cols}")
    for r in rows:
        d = {}
        for j, c in enumerate(cols):
            v = r[j]
            if isinstance(v, bytes):
                v = f'<bytes:{len(v)}>'
            elif isinstance(v, str) and len(v) > 100:
                v = v[:100] + '...'
            d[c] = v
        print(json.dumps(d, ensure_ascii=False, default=str)[:300])
except Exception as e:
    print(f"Error: {e}")

# 4. Count unique users in timeline
print("\n" + "=" * 60)
print("UNIQUE USERS IN TIMELINE")
print("=" * 60)
users = cur.execute("SELECT user_name, COUNT(*) as cnt FROM SnsTimeLine GROUP BY user_name ORDER BY cnt DESC LIMIT 20").fetchall()
for u, c in users:
    print(f"  {u}: {c} posts")

conn.close()
