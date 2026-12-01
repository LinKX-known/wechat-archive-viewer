import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

# Find a moment with a matched image
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=50', timeout=15)
moments = json.loads(r.read())

for m in moments:
    for img in m.get('images', []):
        lid = img.get('local_id', '')
        if lid:
            print(f'Found matched image: {m["nick_name"]} local_id={lid} {img.get("width",0)}x{img.get("height",0)}')
            # Try to fetch it
            try:
                r2 = urllib.request.urlopen(f'http://127.0.0.1:8000/api/media/{lid}', timeout=10)
                data = r2.read()
                ct = r2.headers.get('Content-Type', '?')
                is_jpg = data[:2] == b'\xff\xd8'
                is_png = data[:4] == b'\x89PNG'
                print(f'  Response: {len(data)} bytes, type={ct}, JPEG={is_jpg}, PNG={is_png}')
                if not is_jpg and not is_png:
                    print(f'  NOT A VALID IMAGE! First 20 bytes: {data[:20].hex()}')
                    print(f'  As text: {data[:100]}')
            except Exception as e:
                print(f'  FETCH FAILED: {e}')
            break
    else:
        continue
    break

# Check stats
try:
    r3 = urllib.request.urlopen('http://127.0.0.1:8000/api/image-cache/stats', timeout=10)
    print(f'\nStats: {r3.read().decode()}')
except Exception as e:
    print(f'\nStats failed: {e}')
