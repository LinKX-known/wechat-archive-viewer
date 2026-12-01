"""定位不稳定的真正根因"""
import sys, subprocess, time, json, urllib.request, urllib.parse
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

# === 1. Is backend actually running & responsive? ===
print("=== 1. Backend responsiveness ===")
try:
    t0 = time.time()
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=10)
    print(f"  Health OK in {time.time()-t0:.1f}s: {r.read().decode()}")
except Exception as e:
    print(f"  Health FAIL: {e}")

# === 2. Test image proxy with a real recent post ===
print("\n=== 2. Image proxy test (recent posts) ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20', timeout=15)
    moments = json.loads(r.read())
    tested = ok = fail = 0
    for m in moments:
        for img in m.get('images', []):
            url, token, key = img.get('url',''), img.get('token',''), img.get('key','')
            if not (url and token and key):
                continue
            safe_url = urllib.parse.quote(url, safe='')
            safe_token = urllib.parse.quote(token, safe='')
            proxy = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}'
            t0 = time.time()
            try:
                r2 = urllib.request.urlopen(proxy, timeout=20)
                d = r2.read()
                valid = d[:3]==b'\xff\xd8\xff' or d[:4]==b'\x89PNG'
                elapsed = time.time()-t0
                if valid: ok+=1
                else:
                    fail+=1
                    print(f"  BAD ({elapsed:.1f}s) {m['nick_name'][:8]}: {len(d)}b hex={d[:4].hex()}")
            except Exception as e:
                fail+=1
                print(f"  FAIL ({time.time()-t0:.1f}s) {m['nick_name'][:8]}: {str(e)[:40]}")
            tested+=1
            if tested>=15: break
        if tested>=15: break
    print(f"  Results: {ok} OK, {fail} FAIL out of {tested}")
except Exception as e:
    print(f"  Error: {e}")

# === 3. Check WASM process is alive ===
print("\n=== 3. WASM stdio process ===")
result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq node.exe'], capture_output=True, text=True)
node_lines = [l for l in result.stdout.split('\n') if 'node' in l.lower()]
print(f"  Node processes: {len(node_lines)}")
for l in node_lines[:5]:
    print(f"    {l.strip()}")

# === 4. Check for stuck/zombie python processes ===
print("\n=== 4. Python processes ===")
result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq python.exe'], capture_output=True, text=True)
py_lines = [l for l in result.stdout.split('\n') if 'python' in l.lower()]
print(f"  Python processes: {len(py_lines)}")
for l in py_lines[:8]:
    print(f"    {l.strip()}")

# === 5. Sync service state ===
print("\n=== 5. Sync status ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/sync/status', timeout=10)
    print(f"  {r.read().decode()}")
except Exception as e:
    print(f"  FAIL: {e}")
