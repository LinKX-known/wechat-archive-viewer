import sys, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
r = urllib.request.urlopen('http://127.0.0.1:3000/src/styles/index.css', timeout=5)
css = r.read().decode()
print(f'CSS size: {len(css)} bytes')
checks = ['glass-strong', 'tab-active', 'bubble-self', 'session-selected', 'btn-glass', 'input-glass', 'fade-in', 'backdrop-filter', 'h-screen', 'flex']
for c in checks:
    status = 'OK' if c in css else 'MISSING!'
    print(f'  {c}: {status}')
