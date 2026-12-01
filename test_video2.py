import sys, json, urllib.request, urllib.parse, time
sys.stdout.reconfigure(encoding='utf-8')

print("Fetching moments...")
t0 = time.time()
try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=50', timeout=60)
    moments = json.loads(r.read())
    print(f"Got {len(moments)} moments in {time.time()-t0:.1f}s")
except Exception as e:
    print(f"FAIL: {e} in {time.time()-t0:.1f}s")
    sys.exit(1)

# Find a video
for m in moments:
    vids = m.get('videos', [])
    if not vids:
        continue
    v = vids[0]
    nick = m['nick_name'][:12]
    url = v.get('url', '')
    token = v.get('token', '')
    key = v.get('key', '')
    size = v.get('size', 0)
    too_large = v.get('too_large', False)

    print(f"\nVideo: {nick}")
    print(f"  url: {url[:80]}")
    print(f"  token: {token[:30] if token else 'EMPTY'} (len={len(token)})")
    print(f"  key: {key} type={type(key).__name__}")
    print(f"  size: {size} ({size/1024/1024:.1f}MB)")
    print(f"  too_large: {too_large}")

    # Test via API
    safe_url = urllib.parse.quote(url, safe='')
    safe_token = urllib.parse.quote(token, safe='') if token else ''
    proxy = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}&is_video=true'
    print(f"\n  API proxy test...")
    t1 = time.time()
    try:
        r2 = urllib.request.urlopen(proxy, timeout=30)
        d = r2.read()
        is_mp4 = len(d) > 8 and d[4:8] == b'ftyp'
        print(f"  OK: {len(d)} bytes in {time.time()-t1:.1f}s, MP4={is_mp4}, hex={d[:8].hex()}")
    except Exception as e:
        print(f"  FAIL: {e} in {time.time()-t1:.1f}s")
    break

# Count videos total
total_vids = sum(len(m.get('videos',[])) for m in moments)
with_token = sum(1 for m in moments for v in m.get('videos',[]) if v.get('token'))
too_big = sum(1 for m in moments for v in m.get('videos',[]) if v.get('too_large'))
print(f"\nTotal videos in 50 posts: {total_vids}, with token: {with_token}, too large: {too_big}")
