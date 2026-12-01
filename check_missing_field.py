import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments/users', timeout=30)
users = json.loads(r.read().decode('utf-8'))

hit = [u for u in users if u['username'] == 'wxid_p3v8v0jx3ino21']
print("她的条目:")
print(json.dumps(hit[0], ensure_ascii=False, indent=2) if hit else "NOT FOUND")

tot = sum(u.get('missing_count', 0) for u in users)
aff = sum(1 for u in users if u.get('missing_count', 0) > 0)
print(f"\n全局: 共 {tot} 条已移出缓存, 涉及 {aff}/{len(users)} 个用户")

print("\n缺失最多的 8 个用户:")
for u in sorted(users, key=lambda x: x.get('missing_count', 0), reverse=True)[:8]:
    print(f"  {u['username'][:30]:32s} 现存{u['post_count']:>4}  缺失{u.get('missing_count',0):>4}  合计{u['post_count']+u.get('missing_count',0):>4}")
