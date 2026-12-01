import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=5', timeout=15)
raw = r.read().decode()

# Check raw JSON for key type
import re
keys_in_json = re.findall(r'"key":\s*([^,}]+)', raw)
print(f'Key values in raw JSON: {keys_in_json[:5]}')
# If quoted -> string, if not -> number (precision loss!)

data = json.loads(raw)
for post in data:
    for img in post.get('images', []):
        k = img.get('key', '')
        nick = post['nick_name'][:10]
        print(f'  {nick}: key={k} (type={type(k).__name__}, len={len(str(k))})')
        break
    else:
        continue
    break
