import sys, urllib.request, urllib.parse, json, time
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=5', timeout=15)
m = json.loads(r.read())

for post in m:
    for img in post.get('images', []):
        if img.get('token') and img.get('key'):
            url = img['url']
            token = img['token']
            key = img['key']
            safe_url = urllib.parse.quote(url, safe='')
            safe_token = urllib.parse.quote(token, safe='')
            proxy = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}'
            print(f'Testing: {post["nick_name"][:10]} key={key}')
            print(f'  Proxy URL: {proxy[:100]}...')
            t0 = time.time()
            try:
                r2 = urllib.request.urlopen(proxy, timeout=60)
                d = r2.read()
                ct = r2.headers.get('Content-Type', '?')
                elapsed = time.time() - t0
                print(f'  OK: {len(d)} bytes in {elapsed:.1f}s, type={ct}, hex={d[:4].hex()}')
                is_valid = d[:3] == b'\xff\xd8\xff' or d[:4] == b'\x89PNG'
                print(f'  Valid image: {is_valid}')
            except Exception as e:
                print(f'  FAIL: {e} in {time.time()-t0:.1f}s')
            break
    else:
        continue
    break

# Also test via frontend proxy
print('\n=== Via frontend proxy (port 3000) ===')
for post in m:
    for img in post.get('images', []):
        if img.get('token') and img.get('key'):
            url = img['url']
            token = img['token']
            key = img['key']
            safe_url = urllib.parse.quote(url, safe='')
            safe_token = urllib.parse.quote(token, safe='')
            proxy = f'http://127.0.0.1:3000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}'
            t0 = time.time()
            try:
                r2 = urllib.request.urlopen(proxy, timeout=60)
                d = r2.read()
                ct = r2.headers.get('Content-Type', '?')
                print(f'  OK: {len(d)} bytes in {time.time()-t0:.1f}s, type={ct}, hex={d[:4].hex()}')
            except Exception as e:
                print(f'  FAIL: {e} in {time.time()-t0:.1f}s')
            break
    else:
        continue
    break
