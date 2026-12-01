import sys, json, urllib.request, urllib.parse, time, ssl, re, gzip, subprocess, base64
sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HELPER_JS = r"C:\Users\c1135\Desktop\WECHAT\backend\app\services\native\weflow_wasm_keystream.js"

def wasm_ks(key, size):
    r = subprocess.run(["node", HELPER_JS, str(key), str(size)],
                       capture_output=True, timeout=30,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"WASM failed: {r.stderr.decode()[:200]}")
    return base64.b64decode(r.stdout.strip())

# Get moments with videos
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=50', timeout=15)
moments = json.loads(r.read())

for m in moments:
    vids = m.get('videos', [])
    if not vids:
        continue
    v = vids[0]
    url = v.get('url', '')
    token = v.get('token', '')
    key = v.get('key', '')
    nick = m['nick_name'][:12]

    print(f'Video from {nick}:')
    print(f'  url: {url[:80]}')
    print(f'  token: {token[:30]}...' if token else '  token: EMPTY')
    print(f'  key: {key} (type={type(key).__name__})')
    print(f'  size: {v.get("size",0)} dims: {v.get("width",0)}x{v.get("height",0)}')

    if not url:
        print('  No URL, skipping')
        continue

    # Try direct CDN download
    is_video_url = 'snsvideodownload' in url or 'video' in url
    fixed = url.replace('http://', 'https://')
    if token:
        if is_video_url:
            # Video: token goes first
            base = fixed.split('?')[0]
            existing = fixed.split('?')[1] if '?' in fixed else ''
            fixed = f'{base}?token={token}&idx=1'
            if existing:
                fixed = f'{fixed}&{existing}'
        else:
            sep = '&' if '?' in fixed else '?'
            fixed = f'{fixed}{sep}token={token}&idx=1'

    print(f'  Fixed URL: {fixed[:80]}...')

    try:
        req = urllib.request.Request(fixed, headers={
            'User-Agent': 'MicroMessenger Client',
            'Accept': '*/*',
            'Connection': 'keep-alive',
        })
        resp = urllib.request.urlopen(req, timeout=15, context=ctx)
        raw = resp.read()
        x_enc = resp.headers.get('x-Enc', resp.headers.get('x-enc', '?'))
        ct = resp.headers.get('Content-Type', '?')
        print(f'  CDN: {len(raw)} bytes, x-Enc={x_enc}, CT={ct}')
        print(f'  First 16 hex: {raw[:16].hex()}')

        # Check if already valid MP4
        if len(raw) > 8 and raw[4:8] == b'ftyp':
            print(f'  Already valid MP4!')
        elif key and str(key) != '0':
            # Decrypt first 128KB with ISAAC-64
            decrypt_len = min(131072, len(raw))
            print(f'  Decrypting first {decrypt_len} bytes with ISAAC-64 key={key}...')
            ks = wasm_ks(str(key), decrypt_len)
            result = bytearray(raw)
            for i in range(min(len(ks), len(result))):
                result[i] ^= ks[i]
            result = bytes(result)
            print(f'  Decrypted first 16 hex: {result[:16].hex()}')
            if len(result) > 8 and result[4:8] == b'ftyp':
                print(f'  VALID MP4 after decryption!')
                with open(r'C:\Users\c1135\Desktop\WECHAT\test_video.mp4', 'wb') as f:
                    f.write(result)
                print(f'  Saved to test_video.mp4 ({len(result)} bytes)')
            else:
                print(f'  NOT valid MP4 after decryption')
        else:
            print(f'  No key for decryption')

    except Exception as e:
        print(f'  CDN FAIL: {e}')

    # Also test via API
    print(f'\n  === Via API ===')
    safe_url = urllib.parse.quote(url, safe='')
    safe_token = urllib.parse.quote(token, safe='') if token else ''
    proxy = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}&is_video=true'
    t0 = time.time()
    try:
        r2 = urllib.request.urlopen(proxy, timeout=60)
        d = r2.read()
        ct2 = r2.headers.get('Content-Type', '?')
        is_mp4 = len(d) > 8 and d[4:8] == b'ftyp'
        print(f'  API: {len(d)} bytes in {time.time()-t0:.1f}s, type={ct2}, MP4={is_mp4}')
        print(f'  First 16 hex: {d[:16].hex()}')
    except Exception as e:
        print(f'  API FAIL: {e} in {time.time()-t0:.1f}s')

    break
