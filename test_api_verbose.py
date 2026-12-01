import sys, urllib.request, urllib.parse, json
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=3', timeout=10)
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
            print(f'Proxy URL length: {len(proxy)}')
            print(f'URL param: {url[:60]}')
            print(f'Token: {token[:30]}...')
            print(f'Key: {key}')
            try:
                r2 = urllib.request.urlopen(proxy, timeout=60)
                d = r2.read()
                print(f'OK: {len(d)} bytes, type={r2.headers.get("Content-Type")}')
                print(f'First 8 hex: {d[:8].hex()}')
            except urllib.error.HTTPError as e:
                body = e.read().decode()[:300]
                print(f'HTTP {e.code}: {body}')
            except Exception as e:
                print(f'Error: {e}')
            break
    else:
        continue
    break
