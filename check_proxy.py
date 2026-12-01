import sys, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

url = 'http://127.0.0.1:8000/api/image-proxy?url=http://shmmsns.qpic.cn/mmsns/fGR2GmnSsBrEaTdVGmktqvgicbt7spd01f3IXEniaI23cM1XVqHlIVpqa1icyqehecqyEH8jxQice60/150'
r = urllib.request.urlopen(url, timeout=10)
data = r.read()
ct = r.headers.get('Content-Type', '?')
print(f'Size: {len(data)} bytes')
print(f'First 20 bytes hex: {data[:20].hex()}')
print(f'Content-Type: {ct}')
if data[:2] == b'\xff\xd8':
    print('-> Valid JPEG')
elif data[:4] == b'\x89PNG':
    print('-> Valid PNG')
elif data[:4] == b'GIF8':
    print('-> Valid GIF')
else:
    print(f'-> NOT a valid image! First 200 chars: {data[:200]}')

# Also test the sz URL through proxy
print('\n--- Testing sz URL through proxy ---')
url2 = 'http://127.0.0.1:8000/api/image-proxy?url=http://szmmsns.qpic.cn/mmsns/Nc8GqqLMAIicos1H1W6kJqbUicVf8oOyW4ZDPLbYIrlBowwxGmhnqXGN7VV1XW9rHlsrNZ2t1fUBw/150'
try:
    r2 = urllib.request.urlopen(url2, timeout=15)
    d2 = r2.read()
    ct2 = r2.headers.get('Content-Type', '?')
    print(f'Size: {len(d2)} bytes, Type: {ct2}')
    if d2[:2] == b'\xff\xd8':
        print('-> Valid JPEG')
    elif d2[:4] == b'\x89PNG':
        print('-> Valid PNG')
    else:
        print(f'-> First 200: {d2[:200]}')
except Exception as e:
    print(f'Error: {e}')
