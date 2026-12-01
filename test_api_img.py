import sys, json, urllib.request, urllib.parse, time
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=5', timeout=15)
moments = json.loads(r.read())

for m in moments:
    for img in m.get('images', []):
        url = img.get('url', '')
        token = img.get('token', '')
        key = img.get('key', 0)
        if not url or not token or not key:
            continue

        proxy = f'http://127.0.0.1:8000/api/image-proxy?url={urllib.parse.quote(url, safe="")}&token={urllib.parse.quote(token, safe="")}&key={key}'
        print(f'Testing API: {m["nick_name"][:10]} key={key}')
        t0 = time.time()
        try:
            r2 = urllib.request.urlopen(proxy, timeout=60)
            d = r2.read()
            ct = r2.headers.get('Content-Type', '?')
            is_jpg = d[:3] == b'\xff\xd8\xff'
            print(f'  OK: {len(d)} bytes {ct} JPEG={is_jpg} in {time.time()-t0:.1f}s')
        except Exception as e:
            print(f'  FAIL: {e} in {time.time()-t0:.1f}s')
        break
    else:
        continue
    break
