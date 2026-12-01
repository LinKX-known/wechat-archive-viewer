import sys, urllib.request, ssl
sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 MicroMessenger/7.0.20.1781",
    "Referer": "https://servicewechat.com/",
}

# The working URL - direct access without custom headers
url1 = "http://shmmsns.qpic.cn/mmsns/fGR2GmnSsBrEaTdVGmktqvgicbt7spd01f3IXEniaI23cM1XVqHlIVpqa1icyqehecqyEH8jxQice60/150"
print("=== Direct (no headers) ===")
try:
    r = urllib.request.urlopen(url1, timeout=8)
    d = r.read()
    print(f"  OK: {len(d)} bytes, hex={d[:4].hex()}, type={r.headers.get('Content-Type','?')}")
except Exception as e:
    print(f"  FAIL: {e}")

print("\n=== With WeChat headers ===")
try:
    req = urllib.request.Request(url1, headers=headers)
    r = urllib.request.urlopen(req, timeout=8, context=ctx)
    d = r.read()
    print(f"  OK: {len(d)} bytes, hex={d[:4].hex()}, type={r.headers.get('Content-Type','?')}")
except Exception as e:
    print(f"  FAIL: {e}")

# Now test the sz->sh swap for the expired URL
url2_sh = "http://shmmsns.qpic.cn/mmsns/Nc8GqqLMAIicos1H1W6kJqbUicVf8oOyW4ZDPLbYIrlBowwxGmhnqXGN7VV1XW9rHlsrNZ2t1fUBw/150"
print(f"\n=== sz->sh swap (no headers) ===")
try:
    r = urllib.request.urlopen(url2_sh, timeout=8)
    d = r.read()
    print(f"  OK: {len(d)} bytes, hex={d[:4].hex()}, type={r.headers.get('Content-Type','?')}")
except Exception as e:
    print(f"  FAIL: {e}")

print(f"\n=== sz->sh swap (with headers) ===")
try:
    req = urllib.request.Request(url2_sh, headers=headers)
    r = urllib.request.urlopen(req, timeout=8, context=ctx)
    d = r.read()
    print(f"  OK: {len(d)} bytes, hex={d[:4].hex()}, type={r.headers.get('Content-Type','?')}")
except Exception as e:
    print(f"  FAIL: {e}")
