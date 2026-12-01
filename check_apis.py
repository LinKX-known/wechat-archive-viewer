import sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8')

print('1. Sessions API...')
r = urllib.request.urlopen('http://127.0.0.1:3000/api/sessions?limit=5', timeout=10)
data = json.loads(r.read())
print(f'   OK: {len(data)} sessions')
for s in data[:3]:
    nick = s.get('remark') or s.get('nick_name') or s['username']
    summary = (s.get('summary') or '')[:30]
    print(f'   - {nick}: {summary}')

print('\n2. Messages API...')
if data:
    uname = data[0]['username']
    r2 = urllib.request.urlopen(f'http://127.0.0.1:3000/api/messages/{uname}?limit=3', timeout=15)
    msgs = json.loads(r2.read())
    print(f'   OK: {len(msgs)} messages for {uname}')
    for m in msgs[:2]:
        content = (m.get('content') or '')[:40]
        print(f'   - [type={m["msg_type"]}] {content}')

print('\n3. Frontend page...')
r3 = urllib.request.urlopen('http://127.0.0.1:3000', timeout=5)
html = r3.read().decode()
print(f'   HTML: {len(html)} bytes')
# Check if root div exists
if '<div id="root"></div>' in html:
    print('   Root div: OK')
else:
    print('   Root div: MISSING!')
