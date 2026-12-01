import sys, json, urllib.request, time
sys.stdout.reconfigure(encoding='utf-8')
BASE = 'http://127.0.0.1:8000'

def get(path, timeout=60):
    return json.loads(urllib.request.urlopen(f'{BASE}{path}', timeout=timeout).read().decode('utf-8'))

# 等待后端就绪
print("等待后端就绪...")
for i in range(40):
    try:
        h = get('/api/health', 10)
        if h.get('status') == 'ok':
            print(f"  就绪 (第 {i+1} 次探测)")
            break
    except Exception:
        pass
    time.sleep(3)

print("\n" + "=" * 60)
print("恢复后验证")
print("=" * 60)

c = get('/api/moments/count')
print(f"朋友圈总数: {c['total']}")

users = get('/api/moments/users', 120)
print(f"用户数: {len(users)}")

her = None
for u in users:
    if u['username'] == 'wxid_p3v8v0jx3ino21':
        her = u
        break

if her:
    print(f"\n张瑜倩·3ino21:")
    print(f"  现存条数: {her['post_count']}")
    print(f"  已移出缓存(未恢复): {her.get('missing_count', 0)}")
else:
    print("\n未找到她的条目")

# 汇总
try:
    s = get('/api/moments/summary', 120)
    print(f"\n汇总统计:")
    print(f"  动态: {s.get('total_posts')}")
    print(f"  图片: {s.get('total_images')}")
    print(f"  视频: {s.get('total_videos')}")
    print(f"  点赞: {s.get('total_likes')}")
    print(f"  评论: {s.get('total_comments')}")
    print(f"  人数: {s.get('unique_users')}")
except Exception as e:
    print(f"汇总失败: {e}")

# 月份
try:
    m = get('/api/moments/months', 120)
    print(f"\n月份数: {len(m)}")
    for x in m[:5]:
        print(f"  {x['month']}: {x['count']} 条")
except Exception as e:
    print(f"月份失败: {e}")
