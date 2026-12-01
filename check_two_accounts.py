import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments/users', timeout=20)
users = json.loads(r.read().decode('utf-8'))

targets = ['wxid_dgcwvqv9jbxe19', 'wxid_p3v8v0jx3ino21']
print(f"用户总数: {len(users)}")
print("\n张瑜倩相关条目（按 wxid 精确检查）:")
found = 0
for u in users:
    if u['username'] in targets:
        found += 1
        print(f"  wxid={u['username']}")
        print(f"    nick_name={u['nick_name']}")
        print(f"    raw_nick_name={u.get('raw_nick_name')}")
        print(f"    post_count={u['post_count']}")
        print(f"    usernames={u.get('usernames')}")
print(f"\n找到 {found}/2 个独立条目")

# 验证各自筛选结果
print("\n各自筛选验证:")
for t in targets:
    r2 = urllib.request.urlopen(f'http://127.0.0.1:8000/api/moments?limit=500&username={t}', timeout=20)
    ms = json.loads(r2.read().decode('utf-8'))
    print(f"  {t}: {len(ms)} 条")
