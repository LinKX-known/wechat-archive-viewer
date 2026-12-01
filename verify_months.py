import sys, json, urllib.request
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
BASE = 'http://127.0.0.1:8000'

print("=== 1. 月份统计 API ===")
r = urllib.request.urlopen(f'{BASE}/api/moments/months', timeout=20)
months = json.loads(r.read())
print(f"  返回 {len(months)} 个月份")
for m in months[:8]:
    print(f"    {m['month']}: {m['count']}条 (start={m['start_time']})")

print("\n=== 2. 总数 API ===")
r = urllib.request.urlopen(f'{BASE}/api/moments/count', timeout=20)
print(f"  {r.read().decode()}")

print("\n=== 3. 按月份筛选: 2026-05 ===")
may = next((m for m in months if m['month'] == '2026-05'), None)
if may:
    r = urllib.request.urlopen(
        f"{BASE}/api/moments?limit=5&start_time={may['start_time']}&end_time={may['end_time']}", timeout=20)
    posts = json.loads(r.read())
    print(f"  2026-05 抓到 {len(posts)} 条 (应有 {may['count']} 条)")
    for p in posts:
        ts = datetime.fromtimestamp(p['create_time']).strftime('%Y-%m-%d %H:%M')
        print(f"    [{ts}] {p['nick_name'][:10]}: {(p.get('text') or '')[:40]}")
else:
    print("  未找到 2026-05")

print("\n=== 4. 月份计数校验 (API count vs months) ===")
ok = 0
for m in months[:5]:
    r = urllib.request.urlopen(
        f"{BASE}/api/moments/count?start_time={m['start_time']}&end_time={m['end_time']}", timeout=20)
    c = json.loads(r.read())['total']
    match = 'OK' if c == m['count'] else f'MISMATCH(months={m["count"]})'
    print(f"  {m['month']}: count={c} {match}")
    if c == m['count']:
        ok += 1
print(f"  {ok}/5 一致")
