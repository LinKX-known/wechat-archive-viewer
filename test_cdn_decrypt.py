import sys, json, urllib.request, urllib.parse, time
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20', timeout=15)
moments = json.loads(r.read())

tested = 0
for m in moments:
    for img in m.get('images', []):
        url = img.get('url', '')
        token = img.get('token', '')
        key = img.get('key', 0)
        if not url or not token or not key:
            continue
        nick = m['nick_name'][:12]
        print(f'Testing: {nick} key={key} url={url[:60]}...')
        proxy = f'http://127.0.0.1:8000/api/image-proxy?url={urllib.parse.quote(url, safe="")}&token={urllib.parse.quote(token, safe="")}&key={key}'
        t0 = time.time()
        try:
            r2 = urllib.request.urlopen(proxy, timeout=30)
            d = r2.read()
            ct = r2.headers.get('Content-Type', '?')
            is_jpg = d[:2] == b'\xff\xd8'
            is_png = d[:4] == b'\x89PNG'
            valid = is_jpg or is_png
            print(f'  {"OK" if valid else "BAD"}: {len(d)} bytes {ct} JPEG={is_jpg} PNG={is_png} in {time.time()-t0:.1f}s')
            if valid:
                # Save first successful image
                out = open(r'C:\Users\c1135\Desktop\WECHAT\test_cdn_img.jpg', 'wb')
                out.write(d)
                out.close()
                print(f'  Saved to test_cdn_img.jpg')
        except Exception as e:
            print(f'  FAIL: {e} in {time.time()-t0:.1f}s')
        tested += 1
        if tested >= 5:
            break
    if tested >= 5:
        break

if tested == 0:
    print('No images with token+key found in first 20 moments')
    # Check what fields are available
    for m in moments[:3]:
        for img in m.get('images', [])[:1]:
            print(f'  Image keys: {list(img.keys())}')
            print(f'  url={bool(img.get("url"))} token={bool(img.get("token"))} key={img.get("key",0)}')
