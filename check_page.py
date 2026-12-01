import sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8')

# 1. Check frontend
print("=== Frontend ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:3000', timeout=5)
    html = r.read().decode()
    print(f"  HTML: {len(html)} bytes")
    if '/src/main.jsx' in html:
        print("  main.jsx ref: OK")
    else:
        print("  main.jsx ref: MISSING!")
except Exception as e:
    print(f"  FAIL: {e}")

# 2. Check App.jsx compiles
print("\n=== App.jsx ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:3000/src/App.jsx', timeout=5)
    content = r.read().decode()
    print(f"  Size: {len(content)} bytes")
    if 'Internal server error' in content:
        print("  VITE ERROR!")
        print(content[:500])
    elif 'MomentsFeed' in content:
        print("  MomentsFeed reference: OK")
    else:
        print("  WARNING: MomentsFeed not found in compiled output")
except Exception as e:
    print(f"  FAIL: {e}")

# 3. Check MomentsFeed compiles
print("\n=== MomentsFeed.jsx ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:3000/src/components/MomentsFeed.jsx', timeout=5)
    content = r.read().decode()
    print(f"  Size: {len(content)} bytes")
    if 'Internal server error' in content:
        print("  VITE ERROR!")
        print(content[:500])
    else:
        print("  Compiles OK")
except Exception as e:
    print(f"  FAIL: {e}")

# 4. Check API
print("\n=== API ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5)
    print(f"  Health: {r.read().decode()}")
except Exception as e:
    print(f"  FAIL: {e}")

try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/sessions?limit=2', timeout=10)
    data = json.loads(r.read())
    print(f"  Sessions: {len(data)} items")
except Exception as e:
    print(f"  Sessions FAIL: {e}")

try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=2', timeout=60)
    data = json.loads(r.read())
    print(f"  Moments: {len(data)} items")
    for m in data:
        imgs = m.get('images', [])
        local = sum(1 for i in imgs if i.get('local_id'))
        print(f"    {m['nick_name'][:15]}: {len(imgs)} imgs ({local} local)")
except Exception as e:
    print(f"  Moments FAIL: {e}")

# 5. Check proxy
print("\n=== Proxy ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:3000/api/health', timeout=5)
    print(f"  Proxy health: {r.read().decode()}")
except Exception as e:
    print(f"  Proxy FAIL: {e}")
