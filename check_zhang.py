import sys, json, urllib.request
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8000'

# Get all moments and find 张瑜倩's position
r = urllib.request.urlopen(f'{BASE}/api/moments?limit=20000', timeout=30)
all_moments = json.loads(r.read())
print(f"Total moments: {len(all_moments)}")

zhang_wxids = {'wxid_dgcwvqv9jbxe19', 'wxid_p3v8v0jx3ino21'}
zhang_posts = [(i, m) for i, m in enumerate(all_moments) if m['user_name'] in zhang_wxids]
print(f"张瑜倩 posts: {len(zhang_posts)}")

if zhang_posts:
    first_idx = zhang_posts[0][0]
    last_idx = zhang_posts[-1][0]
    print(f"  Position in feed: #{first_idx+1} to #{last_idx+1} out of {len(all_moments)}")

    # Show her latest posts
    print(f"\n  Her latest 5 posts:")
    for idx, m in zhang_posts[:5]:
        ts = datetime.fromtimestamp(m['create_time']).strftime('%m-%d %H:%M') if m.get('create_time') else '?'
        print(f"    [#{idx+1}] {ts} imgs={len(m.get('images',[]))} {m.get('text','')[:40]}")

    # Show what's around her first post
    print(f"\n  Context around her first post (#{first_idx+1}):")
    for i in range(max(0, first_idx-2), min(len(all_moments), first_idx+3)):
        m = all_moments[i]
        ts = datetime.fromtimestamp(m['create_time']).strftime('%m-%d %H:%M') if m.get('create_time') else '?'
        marker = " <<<" if m['user_name'] in zhang_wxids else ""
        print(f"    [#{i+1}] {ts} {m['nick_name'][:12]}{marker}")

# Check: is the issue that her create_time is wrong/zero?
print(f"\n  Time range of all moments:")
times = [m['create_time'] for m in all_moments if m.get('create_time')]
if times:
    print(f"    Earliest: {datetime.fromtimestamp(min(times)).strftime('%Y-%m-%d %H:%M')}")
    print(f"    Latest:   {datetime.fromtimestamp(max(times)).strftime('%Y-%m-%d %H:%M')}")

zhang_times = [m['create_time'] for _, m in zhang_posts if m.get('create_time')]
if zhang_times:
    print(f"    张瑜倩 earliest: {datetime.fromtimestamp(min(zhang_times)).strftime('%Y-%m-%d %H:%M')}")
    print(f"    张瑜倩 latest:   {datetime.fromtimestamp(max(zhang_times)).strftime('%Y-%m-%d %H:%M')}")
