import sys, json, urllib.request
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20000', timeout=15)
m = json.loads(r.read())
print(f'Total moments: {len(m)}')

if m:
    latest = max(m, key=lambda x: x.get('create_time', 0))
    lt = datetime.fromtimestamp(latest['create_time']).strftime('%m-%d %H:%M')
    print(f'Latest: {lt} by {latest["nick_name"]}')

    valid = [x for x in m if x.get('create_time', 0) > 0]
    oldest = min(valid, key=lambda x: x['create_time'])
    ot = datetime.fromtimestamp(oldest['create_time']).strftime('%m-%d %H:%M')
    print(f'Oldest: {ot} by {oldest["nick_name"]}')

r2 = urllib.request.urlopen('http://127.0.0.1:8000/api/moments/users', timeout=10)
u = json.loads(r2.read())
print(f'Users: {len(u)}')
