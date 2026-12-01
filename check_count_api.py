import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
BASE = 'http://127.0.0.1:8000'

print("=== count 接口按人筛选 ===")
for u in ['wxid_dgcwvqv9jbxe19', 'wxid_p3v8v0jx3ino21']:
    r = urllib.request.urlopen(f'{BASE}/api/moments/count?username={u}', timeout=20)
    print(f"  {u}: {r.read().decode()}")

print("\n=== count 无筛选 ===")
r = urllib.request.urlopen(f'{BASE}/api/moments/count', timeout=20)
print(f"  {r.read().decode()}")

print("\n=== moments 按人筛选第一条 ===")
r = urllib.request.urlopen(f'{BASE}/api/moments?limit=2&username=wxid_dgcwvqv9jbxe19', timeout=20)
d = json.loads(r.read().decode('utf-8'))
print(f"  返回 {len(d)} 条")
for m in d:
    print(f"    {m['user_name']} | {(m.get('text') or '')[:30]}")
