import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

# Get all moments and check local_id status
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=20000', timeout=30)
moments = json.loads(r.read())

total_imgs = 0
local_imgs = 0
total_vids = 0
local_vids = 0

for m in moments:
    for img in m.get('images', []):
        total_imgs += 1
        if img.get('local_id'):
            local_imgs += 1
    for vid in m.get('videos', []):
        total_vids += 1
        if vid.get('local_id'):
            local_vids += 1

print(f'Total moments: {len(moments)}')
print(f'Images: {local_imgs}/{total_imgs} have local_id ({100*local_imgs/max(total_imgs,1):.1f}%)')
print(f'Videos: {local_vids}/{total_vids} have local_id ({100*local_vids/max(total_vids,1):.1f}%)')

# Check media index stats
r2 = urllib.request.urlopen('http://127.0.0.1:8000/api/image-cache/stats', timeout=10)
stats = json.loads(r2.read())
print(f'\nMedia index: {stats}')

# Show a few examples of matched images
print('\nSample matched posts:')
count = 0
for m in moments:
    matched_imgs = [i for i in m.get('images', []) if i.get('local_id')]
    matched_vids = [v for v in m.get('videos', []) if v.get('local_id')]
    if matched_imgs or matched_vids:
        print(f'  {m["nick_name"][:12]}: {len(matched_imgs)} imgs, {len(matched_vids)} vids matched')
        for img in matched_imgs[:1]:
            print(f'    img local_id={img["local_id"]} {img.get("width",0)}x{img.get("height",0)}')
        for vid in matched_vids[:1]:
            print(f'    vid local_id={vid["local_id"]} {vid.get("width",0)}x{vid.get("height",0)}')
        count += 1
        if count >= 5:
            break
