import sys, json, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding='utf-8')

# Get a moment with image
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
        r2 = urllib.request.urlopen(proxy, timeout=30)
        data = r2.read()

        print(f'Size: {len(data)} bytes')
        print(f'First 32 hex: {data[:32].hex()}')
        print(f'Content-Type: {r2.headers.get("Content-Type")}')

        # Save raw for analysis
        with open(r'C:\Users\c1135\Desktop\WECHAT\test_raw.bin', 'wb') as f:
            f.write(data)
        print('Saved to test_raw.bin')

        # Now test ISAAC-64 directly
        print('\n=== Testing ISAAC-64 directly ===')
        # Download raw encrypted data from CDN
        fixed_url = url.replace('http://', 'https://')
        fixed_url = fixed_url.replace('/150', '/0')
        sep = '&' if '?' in fixed_url else '?'
        fixed_url = f'{fixed_url}{sep}token={token}&idx=1'

        req = urllib.request.Request(fixed_url, headers={
            'User-Agent': 'MicroMessenger Client',
            'Accept': '*/*',
        })
        import ssl
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        resp = urllib.request.urlopen(req, timeout=15, context=ctx)
        raw = resp.read()
        x_enc = resp.headers.get('x-Enc', '0')
        print(f'Raw CDN: {len(raw)} bytes, x-Enc={x_enc}, first 16 hex: {raw[:16].hex()}')

        # Check if gzip
        if raw[:2] == b'\x1f\x8b':
            import gzip
            raw = gzip.decompress(raw)
            print(f'After gzip decompress: {len(raw)} bytes')

        # Decrypt with ISAAC-64
        sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')
        from app.services.isaac64 import decrypt_sns_media
        decrypted = decrypt_sns_media(raw, key, is_video=False)
        print(f'Decrypted: {len(decrypted)} bytes, first 16 hex: {decrypted[:16].hex()}')
        is_jpg = decrypted[:2] == b'\xff\xd8'
        is_png = decrypted[:4] == b'\x89PNG'
        print(f'JPEG={is_jpg} PNG={is_png}')

        if is_jpg or is_png:
            ext = '.jpg' if is_jpg else '.png'
            with open(rf'C:\Users\c1135\Desktop\WECHAT\test_decrypted_cdn{ext}', 'wb') as f:
                f.write(decrypted)
            print(f'Saved to test_decrypted_cdn{ext}')
        else:
            # Try without decrypt (maybe not encrypted)
            if raw[:2] == b'\xff\xd8' or raw[:4] == b'\x89PNG':
                print('Raw data is already a valid image! No decryption needed.')
            else:
                print(f'Raw first 32 hex: {raw[:32].hex()}')
                # Maybe the key is wrong, try key=0 (no decrypt)
                print(f'\nTrying without decryption...')
                if raw[:2] == b'\xff\xd8':
                    print('Raw is JPEG!')

        break
    else:
        continue
    break
