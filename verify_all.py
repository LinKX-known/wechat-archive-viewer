import sys, json, urllib.request
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

# Sessions
r = urllib.request.urlopen('http://127.0.0.1:8000/api/sessions?limit=3', timeout=10)
s = json.loads(r.read())
print('Sessions:')
for x in s[:3]:
    n = x.get('remark') or x.get('nick_name') or x['username']
    t = datetime.fromtimestamp(x['last_timestamp']).strftime('%H:%M') if x.get('last_timestamp') else '?'
    summary = (x.get('summary') or '')[:25]
    print(f'  {n}: {t} | {summary}')

# Messages - latest
for x in s:
    if x['username'] != 'notifymessage':
        r2 = urllib.request.urlopen(f'http://127.0.0.1:8000/api/messages/{x["username"]}?limit=2', timeout=15)
        msgs = json.loads(r2.read())
        if msgs:
            t = datetime.fromtimestamp(msgs[-1]['timestamp']).strftime('%m-%d %H:%M')
            nick = x.get('remark') or x.get('nick_name') or x['username']
            print(f'\nLatest msg for {nick}: {t}')
            c = (msgs[-1].get('content') or '')[:50]
            print(f'  Content: {c}')
        break

# Moments total count
r3 = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20000', timeout=15)
all_m = json.loads(r3.read())
print(f'\nMoments total: {len(all_m)}')

r4 = urllib.request.urlopen('http://127.0.0.1:8000/api/moments/users', timeout=10)
u = json.loads(r4.read())
print(f'Moment users: {len(u)}')

if all_m:
    latest = max(all_m, key=lambda x: x.get('create_time', 0))
    t = datetime.fromtimestamp(latest['create_time']).strftime('%m-%d %H:%M')
    print(f'Latest moment: {t} by {latest["nick_name"]}')
    oldest = min(all_m, key=lambda x: x.get('create_time', 0) if x.get('create_time', 0) > 0 else float('inf'))
    t2 = datetime.fromtimestamp(oldest['create_time']).strftime('%m-%d %H:%M')
    print(f'Oldest moment: {t2} by {oldest["nick_name"]}')
