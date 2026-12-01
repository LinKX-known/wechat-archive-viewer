"""Test ISAAC-64 decryption using WeFlow's WASM via Node.js subprocess"""
import sys, json, urllib.request, urllib.parse, ssl, re, gzip, subprocess, os
sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

NATIVE_DIR = r"C:\Users\c1135\Desktop\WECHAT\backend\app\services\native"
HELPER_JS = os.path.join(NATIVE_DIR, "weflow_wasm_keystream.js")

def wasm_keystream(key: str, size: int) -> bytes:
    """Generate keystream using WeFlow's WASM via Node.js"""
    result = subprocess.run(
        ["node", HELPER_JS, str(key), str(size)],
        capture_output=True, timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
    )
    if result.returncode != 0:
        raise RuntimeError(f"WASM failed: {result.stderr.decode()[:200]}")
    import base64
    return base64.b64decode(result.stdout.strip())

# Get a moment with image
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20', timeout=15)
moments = json.loads(r.read())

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

        nick = m['nick_name'][:12]
        print(f'Testing: {nick} key={key}')

        # Download
        req = urllib.request.Request(fixed, headers={
            'User-Agent': 'MicroMessenger Client',
            'Accept': '*/*',
            'Accept-Encoding': 'gzip, deflate, br',
        })
        resp = urllib.request.urlopen(req, timeout=15, context=ctx)
        raw = resp.read()
        x_enc = resp.headers.get('x-Enc', resp.headers.get('x-enc', '?'))
        print(f'  Raw: {len(raw)} bytes, x-Enc={x_enc}')

        # Handle gzip
        if raw[:2] == b'\x1f\x8b':
            raw = gzip.decompress(raw)
            print(f'  After gzip: {len(raw)} bytes')

        # Check if already valid
        if raw[:3] == b'\xff\xd8\xff':
            print(f'  Already valid JPEG!')
            with open(r'C:\Users\c1135\Desktop\WECHAT\test_wasm_valid.jpg', 'wb') as f:
                f.write(raw)
            break

        # Decrypt with WASM
        print(f'  Generating WASM keystream for {len(raw)} bytes...')
        ks = wasm_keystream(str(key), len(raw))
        print(f'  Keystream: {len(ks)} bytes, first 16 hex: {ks[:16].hex()}')

        decrypted = bytes(a ^ b for a, b in zip(raw, ks))
        is_jpg = decrypted[:3] == b'\xff\xd8\xff'
        is_png = decrypted[:8] == b'\x89PNG\r\n\x1a\n'
        print(f'  Decrypted: JPEG={is_jpg} PNG={is_png} first16={decrypted[:16].hex()}')

        if is_jpg or is_png:
            ext = '.jpg' if is_jpg else '.png'
            out_path = rf'C:\Users\c1135\Desktop\WECHAT\test_wasm_decrypted{ext}'
            with open(out_path, 'wb') as f:
                f.write(decrypted)
            print(f'  SAVED to test_wasm_decrypted{ext} ({len(decrypted)} bytes)')
        else:
            print(f'  STILL NOT VALID after WASM decrypt')

        break
    else:
        continue
    break
