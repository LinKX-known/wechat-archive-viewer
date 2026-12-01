import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')
from app.services.sns_service import SnsService

svc = SnsService()
svc._do_preload()

vids = sum(len(m.get('videos',[])) for m in svc._all_moments)
with_token = sum(1 for m in svc._all_moments for v in m.get('videos',[]) if v.get('token'))
too_big = sum(1 for m in svc._all_moments for v in m.get('videos',[]) if v.get('too_large'))
print(f'Moments: {len(svc._all_moments)}, Videos: {vids}, With token: {with_token}, Too large: {too_big}')

# Show first small video with token
for m in svc._all_moments:
    for v in m.get('videos', []):
        if v.get('token') and not v.get('too_large'):
            nick = m['nick_name'][:12]
            sz = v['size']
            k = v['key']
            tl = len(v['token'])
            print(f'Small video with token: {nick} size={sz} key={k} token_len={tl}')
            break
    else:
        continue
    break
