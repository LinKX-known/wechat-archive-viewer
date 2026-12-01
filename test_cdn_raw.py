"""Test CDN download without decryption - check if raw data is already valid"""
import sys, json, urllib.request, urllib.parse, ssl, re, gzip
sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20', timeout=15)
moments = json.loads(r.read())

for m in moments:
    for img in m.get('images', []):
        url = img.get('url', '')
        token = img.get('token', '')
        key = img.get('key', 0)
        if not url or not token:
            continue

        # Fix URL like WeFlow does
        fixed = url.replace('http://', 'https://')
        fixed = re.sub(r'/150($|\?)', r'/0\1', fixed)
        sep = '&' if '?' in fixed else '?'
        fixed = f'{fixed}{sep}token={token}&idx=1'

        nick = m['nick_name'][:12]
        print(f'\n=== {nick} key={key} ===')
        print(f'  URL: {fixed[:80]}...')

        try:
            req = urllib.request.Request(fixed, headers={
                'User-Agent': 'MicroMessenger Client',
                'Accept': '*/*',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
            })
            resp = urllib.request.urlopen(req, timeout=15, context=ctx)
            raw = resp.read()
            x_enc = resp.headers.get('x-Enc', resp.headers.get('x-enc', '?'))
            ct = resp.headers.get('Content-Type', '?')
            ce = resp.headers.get('Content-Encoding', '?')
            print(f'  Raw: {len(raw)} bytes, x-Enc={x_enc}, CT={ct}, CE={ce}')
            print(f'  First 16 hex: {raw[:16].hex()}')

            # Handle gzip
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)
                print(f'  After gzip: {len(raw)} bytes, first 16 hex: {raw[:16].hex()}')

            # Check if already valid image
            is_jpg = raw[:3] == b'\xff\xd8\xff'
            is_png = raw[:8] == b'\x89PNG\r\n\x1a\n'
            is_gif = raw[:6] in (b'GIF87a', b'GIF89a')
            is_webp = raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'

            if is_jpg:
                print(f'  ALREADY VALID JPEG! No decryption needed.')
                with open(r'C:\Users\c1135\Desktop\WECHAT\test_valid.jpg', 'wb') as f:
                    f.write(raw)
                print(f'  Saved to test_valid.jpg')
            elif is_png:
                print(f'  ALREADY VALID PNG!')
            elif is_gif:
                print(f'  ALREADY VALID GIF!')
            elif is_webp:
                print(f'  ALREADY VALID WEBP!')
            else:
                print(f'  NOT a valid image. Need ISAAC-64 decryption.')
                # Try decrypt
                sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')
                from app.services.isaac64 import decrypt_sns_media
                dec = decrypt_sns_media(raw, key)
                is_jpg2 = dec[:3] == b'\xff\xd8\xff'
                is_png2 = dec[:8] == b'\x89PNG\r\n\x1a\n'
                print(f'  After ISAAC-64: JPEG={is_jpg2} PNG={is_png2} first16={dec[:16].hex()}')
                if is_jpg2 or is_png2:
                    ext = '.jpg' if is_jpg2 else '.png'
                    with open(rf'C:\Users\c1135\Desktop\WECHAT\test_decrypted{ext}', 'wb') as f:
                        f.write(dec)
                    print(f'  Saved to test_decrypted{ext}')

        except Exception as e:
            print(f'  ERROR: {e}')

        break
    else:
        continue
    break
