import sys, json, urllib.request, urllib.parse, ssl, re, gzip, subprocess, os, base64
sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HELPER_JS = r"C:\Users\c1135\Desktop\WECHAT\backend\app\services\native\weflow_wasm_keystream.js"

def wasm_ks(key, size):
    r = subprocess.run(["node", HELPER_JS, str(key), str(size)],
                       capture_output=True, timeout=30,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    return base64.b64decode(r.stdout.strip())

# Get moments and try each image
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=50', timeout=15)
moments = json.loads(r.read())

success = 0
fail_404 = 0
fail_other = 0

for m in moments:
    for img in m.get('images', []):
        url = img.get('url', '')
        token = img.get('token', '')
        key = img.get('key', 0)
        if not url or not token or not key:
            continue

        fixed = url.replace('http://', 'https://')
        fixed = re.sub(r'/150($|\?)', r'/0\1', fixed)
        sep = '&' if '?' in fixed else '?'
        fixed = f'{fixed}{sep}token={token}&idx=1'

        try:
            req = urllib.request.Request(fixed, headers={
                'User-Agent': 'MicroMessenger Client',
                'Accept': '*/*',
                'Accept-Encoding': 'gzip, deflate, br',
            })
            resp = urllib.request.urlopen(req, timeout=10, context=ctx)
            raw = resp.read()
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)

            # Check if already valid
            if raw[:3] == b'\xff\xd8\xff' or raw[:8] == b'\x89PNG\r\n\x1a\n':
                print(f'  OK (no decrypt needed): {m["nick_name"][:10]} {len(raw)}b')
                success += 1
                continue

            # Decrypt
            ks = wasm_ks(str(key), len(raw))
            dec = bytes(a ^ b for a, b in zip(raw, ks))
            if dec[:3] == b'\xff\xd8\xff' or dec[:8] == b'\x89PNG\r\n\x1a\n':
                print(f'  OK (WASM decrypt): {m["nick_name"][:10]} {len(dec)}b')
                success += 1
                # Save first success
                if success == 1:
                    ext = '.jpg' if dec[:2] == b'\xff\xd8' else '.png'
                    with open(rf'C:\Users\c1135\Desktop\WECHAT\test_final_img{ext}', 'wb') as f:
                        f.write(dec)
            else:
                print(f'  BAD decrypt: {m["nick_name"][:10]} first16={dec[:8].hex()}')
                fail_other += 1

        except urllib.error.HTTPError as e:
            if e.code == 404:
                fail_404 += 1
            else:
                print(f'  HTTP {e.code}: {m["nick_name"][:10]}')
                fail_other += 1
        except Exception as e:
            print(f'  ERR: {m["nick_name"][:10]} {str(e)[:40]}')
            fail_other += 1

    if success + fail_404 + fail_other >= 20:
        break

print(f'\nResults: {success} success, {fail_404} CDN-404, {fail_other} other errors (tested {success+fail_404+fail_other})')
