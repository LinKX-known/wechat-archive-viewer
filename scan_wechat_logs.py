"""扫描微信自身日志 xlog, 寻找朋友圈数据载荷"""
import sys, os, glob
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = b'wxid_p3v8v0jx3ino21'
MARKERS = {
    'SnsDataItem': b'<SnsDataItem',
    'createTime': b'<createTime>',
    'contentDesc': b'<contentDesc>',
    'SnsTimeLine': b'SnsTimeLine',
    'sns_timeline': b'sns_timeline',
    'her_wxid': TARGET,
}

log_dir = Path(r"C:\Users\c1135\AppData\Roaming\Tencent\xwechat\log")
files = sorted(glob.glob(str(log_dir / "*.xlog")))
print(f"找到 {len(files)} 个 xlog 文件\n")

results = []
for fp in files:
    try:
        st = os.stat(fp)
    except Exception:
        continue
    size = st.st_size
    if size < 100_000:
        continue
    # 分块扫描大文件
    counts = {k: 0 for k in MARKERS}
    CHUNK = 8 * 1024 * 1024
    try:
        with open(fp, 'rb') as f:
            while True:
                chunk = f.read(CHUNK)
                if not chunk:
                    break
                for k, m in MARKERS.items():
                    counts[k] += chunk.count(m)
    except Exception as e:
        print(f"{os.path.basename(fp)}: 读取失败 {e}")
        continue
    mt = datetime.fromtimestamp(st.st_mtime).strftime('%m-%d %H:%M')
    total_hits = sum(counts.values())
    results.append((mt, size, os.path.basename(fp), counts, total_hits))

print(f"{'时间':<14}{'MB':>8}  {'SnsDataItem':>12}{'createTime':>11}{'contentDesc':>12}{'her_wxid':>9}  文件")
print("-" * 100)
for mt, size, name, counts, tot in results:
    print(f"{mt:<14}{size/1024/1024:>8.1f}  {counts['SnsDataItem']:>12}{counts['createTime']:>11}"
          f"{counts['contentDesc']:>12}{counts['her_wxid']:>9}  {name}")

# 重点: 今天和昨天
print("\n" + "=" * 70)
print("重点检查: 今天 + 昨天 的日志")
print("=" * 70)
for mt, size, name, counts, tot in results:
    if name in ('mm_20261201.xlog', 'mm_20261130.xlog', 'mm1_20261201.xlog'):
        print(f"\n{name} ({size/1024/1024:.1f}MB):")
        for k, v in counts.items():
            if v:
                print(f"  {k}: {v} 次")
        if counts['her_wxid'] > 0 or counts['SnsDataItem'] > 0:
            print("  ★ 含朋友圈相关内容, 提取上下文...")
            with open(log_dir / name, 'rb') as f:
                data = f.read()
            for key in ['SnsDataItem', 'her_wxid']:
                marker = MARKERS[key]
                idx = data.find(marker)
                if idx < 0:
                    continue
                ctx = data[max(0, idx-1500): idx+3000].decode('utf-8', errors='replace')
                print(f"\n  [{key}] 上下文:")
                print("  " + ctx.replace('\x00', '.').replace('\n', ' ')[:1200])
        else:
            print("  未发现朋友圈明文")
