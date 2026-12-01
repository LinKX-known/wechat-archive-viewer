"""对比截图中的历史数据 vs 当前数据"""
import sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8000'

print("=" * 70)
print("截图中的历史数据 (约 10:53) vs 当前数据")
print("=" * 70)

# 截图中的数据
old = {
    "动态总数": 10000,
    "图片总数": 21262,
    "视频总数": 831,
    "点赞总数": 1285,
    "评论总数": 759,
    "用户数": 281,
}

# 当前数据
try:
    r = urllib.request.urlopen(f'{BASE}/api/moments/count', timeout=30)
    cur_total = json.loads(r.read().decode())['total']
except Exception as e:
    cur_total = f"ERROR: {e}"

try:
    r = urllib.request.urlopen(f'{BASE}/api/moments/summary', timeout=30)
    cur_summary = json.loads(r.read().decode())
except Exception as e:
    cur_summary = {"error": str(e)}

try:
    r = urllib.request.urlopen(f'{BASE}/api/moments/users', timeout=30)
    cur_users = json.loads(r.read().decode())
    cur_user_count = len(cur_users)
except Exception as e:
    cur_user_count = f"ERROR: {e}"

cur = {
    "动态总数": cur_total,
    "图片总数": cur_summary.get('total_images', '?'),
    "视频总数": cur_summary.get('total_videos', '?'),
    "点赞总数": cur_summary.get('total_likes', '?'),
    "评论总数": cur_summary.get('total_comments', '?'),
    "用户数": cur_user_count,
}

print(f"\n{'指标':<12}{'截图(10:53)':>14}{'当前':>14}{'差异':>14}")
print("-" * 56)
for k in old:
    o = old[k]
    c = cur.get(k, '?')
    try:
        diff = int(c) - int(o)
        diff_str = f"{diff:+d}"
    except Exception:
        diff_str = "?"
    print(f"{k:<12}{o:>14}{str(c):>14}{diff_str:>14}")

print("\n" + "=" * 70)
print("分析")
print("=" * 70)

try:
    total_diff = int(cur_total) - 10000
    print(f"\n动态总数: 截图时 10000 → 现在 {cur_total}")
    print(f"  差异: {total_diff:+d}")
    if total_diff > 0:
        print(f"  说明: 微信在这段时间内新增了 {total_diff} 条朋友圈(你刷朋友圈时微信会拉取新数据)")
    elif total_diff < 0:
        print(f"  说明: 减少了 {abs(total_diff)} 条")
    else:
        print(f"  说明: 数量完全一致")
except Exception:
    pass

try:
    user_diff = int(cur_user_count) - 281
    print(f"\n用户数: 截图时 281 → 现在 {cur_user_count}")
    print(f"  差异: {user_diff:+d}")
    if user_diff > 0:
        print(f"  说明: 新增了 {user_diff} 个发过朋友圈的用户")
except Exception:
    pass

# 检查截图对应的 git commit
print(f"\n截图对应的 git commit:")
print(f"  088461b 2026-12-01 10:53:16 feat: 朋友圈完整功能")
print(f"  该 commit 的验证输出就是截图内容")
