import sys, json, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding='utf-8')

req = urllib.request.Request('http://127.0.0.1:8000/api/moments?limit=50')
with urllib.request.urlopen(req, timeout=15) as resp:
    data = json.loads(resp.read())

tested = 0
success = 0
for m in data:
    for img in m.get('images', []):
        w = img.get('width', 0)
        h = img.get('height', 0)
        url = img.get('url') or img.get('thumb', '')
        if not url or not w or not h:
            continue
        safe_url = urllib.parse.quote(url, safe='')
        proxy_url = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&width={w}&height={h}'
        try:
            r = urllib.request.urlopen(proxy_url, timeout=30)
            d = r.read()
            is_jpg = d[:2] == b'\xff\xd8'
            nick = m['nick_name'][:12]
            print(f'  OK {len(d):>7} bytes {"JPEG" if is_jpg else "??"} ({w}x{h}) {nick}')
            success += 1
        except Exception as e:
            nick = m['nick_name'][:12]
            print(f'  FAIL ({w}x{h}) {nick}: {str(e)[:40]}')
        tested += 1
        if tested >= 15:
            break
    if tested >= 15:
        break

print(f'\nResults: {success}/{tested} images decrypted successfully')
