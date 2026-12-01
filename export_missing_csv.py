"""导出全局缺失清单到 CSV, 便于对照微信客户端逐个补拉"""
import sys, json, csv, urllib.request
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8000'
out = r"C:\Users\c1135\Desktop\WECHAT\缺失朋友圈清单.csv"

# 用户昵称映射
r = urllib.request.urlopen(f'{BASE}/api/moments/users', timeout=30)
users = json.loads(r.read().decode('utf-8'))
name_map = {u['username']: u['nick_name'] for u in users}

r = urllib.request.urlopen(f'{BASE}/api/moments/missing', timeout=60)
data = json.loads(r.read().decode('utf-8'))

print(f"全局缺失: {data['total']} 条")

# 按用户+月统计
from collections import Counter
per_user_month = Counter()
for it in data['items']:
    pass  # items 不含 username，需要按用户逐个查

rows = []
for u in users:
    uname = u['username']
    if u.get('missing_count', 0) <= 0:
        continue
    try:
        r2 = urllib.request.urlopen(
            f"{BASE}/api/moments/missing?username={uname}", timeout=30)
        d2 = json.loads(r2.read().decode('utf-8'))
        if d2['total'] == 0:
            continue
        rows.append({
            '昵称': u['nick_name'],
            'wxid': uname,
            '现存条数': u['post_count'],
            '缺失条数': d2['total'],
            '缺失月份分布': ', '.join(f"{m}:{c}" for m, c in d2['by_month'].items()),
        })
    except Exception as e:
        print(f"  查询 {name_map.get(uname, uname)} 失败: {e}")

rows.sort(key=lambda x: x['缺失条数'], reverse=True)

with open(out, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=['昵称', 'wxid', '现存条数', '缺失条数', '缺失月份分布'])
    w.writeheader()
    for r_ in rows:
        w.writerow(r_)

tot = sum(r_['缺失条数'] for r_ in rows)
print(f"已导出 {len(rows)} 个用户, 合计缺失 {tot} 条 -> {out}")

print("\n缺失最多的 15 人:")
for r_ in rows[:15]:
    print(f"  {r_['昵称'][:20]:22s} 现存{r_['现存条数']:>4} 缺{r_['缺失条数']:>4}  {r_['缺失月份分布'][:60]}")
