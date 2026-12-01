"""检查: API分页是否连续(能否翻到5月), 以及两个账号的逐月分布"""
import sys, json, urllib.request
from datetime import datetime
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8000'

print("=" * 60)
print("1. API 分页连续性检查 (模拟前端滚动)")
print("=" * 60)
seen = []
offset = 0
page = 0
while page < 12:
    r = urllib.request.urlopen(f'{BASE}/api/moments?limit=30&offset={offset}', timeout=20)
    data = json.loads(r.read())
    if not data:
        print(f"  第{page+1}页: 空, 停止")
        break
    tids = [m['tid'] for m in data]
    times = [m.get('create_time', 0) for m in data if m.get('create_time')]
    oldest = datetime.fromtimestamp(min(times)).strftime('%m-%d') if times else '?'
    print(f"  第{page+1}页 offset={offset}: {len(data)}条, 最旧{oldest}, tid范围{min(tids)}~{max(tids)}")
    seen.extend(tids)
    offset += len(data)
    page += 1

dupes = [t for t, c in Counter(seen).items() if c > 1]
print(f"\n  累计 {len(seen)} 条, 重复 {len(dupes)} 条")
if dupes:
    print(f"  *** 分页有重复! 这会导致内容错乱 ***")

print("\n" + "=" * 60)
print("2. 两个张瑜倩账号的逐月分布")
print("=" * 60)
for wxid, label in [('wxid_dgcwvqv9jbxe19','Delayney-(81条)'), ('wxid_p3v8v0jx3ino21','晚夜玉衡')]:
    r = urllib.request.urlopen(f'{BASE}/api/moments?limit=500&username={wxid}', timeout=20)
    ms = json.loads(r.read())
    hist = Counter()
    for m in ms:
        ct = m.get('create_time', 0)
        if ct:
            d = datetime.fromtimestamp(ct)
            hist[f"{d.year}-{d.month:02d}"] += 1
    print(f"\n  {label}: 共 {len(ms)} 条")
    for ym in sorted(hist.keys(), reverse=True):
        print(f"    {ym}: {hist[ym]}")
