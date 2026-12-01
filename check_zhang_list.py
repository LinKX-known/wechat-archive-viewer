import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments/users', timeout=15)
users = json.loads(r.read())

zhang = [(i, u) for i, u in enumerate(users) if '张瑜倩' in u.get('nick_name', '')]
print(f'张瑜倩 appears {len(zhang)} times in user list:')
for i, u in zhang:
    print(f'  Position #{i+1}: {u["username"]} -> {u["nick_name"]} ({u["post_count"]} posts)')

print(f'\nTotal users: {len(users)}')

# The fix: merge same-name users in the API response
# For now, just show what the frontend sees
print('\nFirst 20 users in list:')
for i, u in enumerate(users[:20]):
    print(f'  #{i+1}: {u["nick_name"][:12]} ({u["post_count"]} posts)')
