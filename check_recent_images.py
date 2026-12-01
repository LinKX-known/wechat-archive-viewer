import sys, json, urllib.request, urllib.parse, time
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8000'
r = urllib.request.urlopen(f'{BASE}/api/moments?limit=8', timeout=20)
ms = json.loads(r.read().decode('utf-8'))

print("最近 8 条朋友圈的图片加载测试:")
ok = fail = 0
for m in ms:
    for img in m.get('images', [])[:2]:
        url, token, key = img.get('url',''), img.get('token',''), img.get('key','')
        if not (url and token and key):
            print(f"  [跳过] {m['nick_name'][:8]}: 无token")
            continue
        thumb = img.get('thumb') or url
        su = urllib.parse.quote(thumb, safe='')
        st = urllib.parse.quote(token, safe='')
        proxy = f'{BASE}/api/image-proxy?url={su}&token={st}&key={key}'
        t0 = time.time()
        try:
            r2 = urllib.request.urlopen(proxy, timeout=25)
            d = r2.read()
            valid = d[:3] == b'\xff\xd8\xff' or d[:4] == b'\x89PNG'
            el = time.time()-t0
            if valid:
                ok += 1
                print(f"  [OK]   {m['nick_name'][:8]:10s} {len(d):>7}b {el:.1f}s")
            else:
                fail += 1
                print(f"  [BAD]  {m['nick_name'][:8]:10s} {len(d):>7}b hex={d[:4].hex()} {el:.1f}s")
        except Exception as e:
            fail += 1
            print(f"  [FAIL] {m['nick_name'][:8]:10s} {str(e)[:40]} {time.time()-t0:.1f}s")
print(f"\n结果: {ok} OK, {fail} 失败")
