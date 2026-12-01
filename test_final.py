import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=10', timeout=60)
data = json.loads(r.read())

total_imgs = 0
local_imgs = 0
total_vids = 0
local_vids = 0

for m in data:
    nick = m['nick_name'][:12]
    imgs = m.get('images', [])
    vids = m.get('videos', [])
    li = sum(1 for i in imgs if i.get('local_id'))
    lv = sum(1 for v in vids if v.get('local_id'))
    total_imgs += len(imgs)
    local_imgs += li
    total_vids += len(vids)
    local_vids += lv
    print(f'  {nick}: {len(imgs)} imgs ({li} local), {len(vids)} vids ({lv} local)')
    for img in imgs[:2]:
        lid = img.get('local_id', '')
        status = 'LOCAL' if lid else 'CDN-only'
        w = img.get('width', 0)
        h = img.get('height', 0)
        md5 = img.get('md5', '')[:12]
        print(f'    img: {status} {w}x{h} md5={md5}')
    for v in vids[:1]:
        lid = v.get('local_id', '')
        status = 'LOCAL' if lid else 'CDN-only'
        print(f'    vid: {status} {v.get("width",0)}x{v.get("height",0)} size={v.get("size",0)}')

print(f'\n=== Totals: {local_imgs}/{total_imgs} images local, {local_vids}/{total_vids} videos local ===')

# Test fetching a local image
for m in data:
    for img in m.get('images', []):
        lid = img.get('local_id', '')
        if lid:
            try:
                r2 = urllib.request.urlopen(f'http://127.0.0.1:8000/api/media/{lid}', timeout=10)
                d = r2.read()
                is_jpg = d[:2] == b'\xff\xd8'
                print(f'\n  Media fetch test: {lid} -> {len(d)} bytes JPEG={is_jpg}')
            except Exception as e:
                print(f'\n  Media fetch FAIL: {e}')
            break
    else:
        continue
    break

# Test fetching a local video
for m in data:
    for v in m.get('videos', []):
        lid = v.get('local_id', '')
        if lid:
            try:
                r3 = urllib.request.urlopen(f'http://127.0.0.1:8000/api/media/{lid}', timeout=10)
                d = r3.read()
                print(f'  Video fetch test: {lid} -> {len(d)} bytes header={d[:4].hex()}')
            except Exception as e:
                print(f'  Video fetch FAIL: {e}')
            break
    else:
        continue
    break
