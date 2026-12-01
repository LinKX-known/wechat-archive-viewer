import sys, json, urllib.request, time
sys.stdout.reconfigure(encoding='utf-8')

t0 = time.time()
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20000', timeout=30)
d = json.loads(r.read())
elapsed = time.time() - t0
print(f'Total moments: {len(d)} in {elapsed:.1f}s')

total_vids = sum(len(m.get('videos',[])) for m in d)
vids_with_token = sum(1 for m in d for v in m.get('videos',[]) if v.get('token'))
vids_too_large = sum(1 for m in d for v in m.get('videos',[]) if v.get('too_large'))
total_imgs = sum(len(m.get('images',[])) for m in d)
imgs_with_token = sum(1 for m in d for i in m.get('images',[]) if i.get('token'))

print(f'Images: {total_imgs} total, {imgs_with_token} with token')
print(f'Videos: {total_vids} total, {vids_with_token} with token, {vids_too_large} too large')

# Show first video details
for m in d:
    if m.get('videos'):
        v = m['videos'][0]
        print(f'\nFirst video: {m["nick_name"][:12]}')
        print(f'  url: {(v.get("url") or "")[:80]}')
        print(f'  token: {(v.get("token") or "")[:30]} (len={len(v.get("token",""))})')
        print(f'  key: {v.get("key","")} type={type(v.get("key","")).__name__}')
        print(f'  size: {v.get("size",0)} too_large: {v.get("too_large",False)}')
        break
