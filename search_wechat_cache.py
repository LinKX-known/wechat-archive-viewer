"""搜索微信自己的 webview/radium 缓存, 看是否有朋友圈数据缓存"""
import sys, os, re
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = b'wxid_p3v8v0jx3ino21'
MARKERS = [b'<SnsDataItem', b'createTime', b'contentDesc', b'SnsTimeLine', b'replaceText', b'timelineObject']

roots = [
    r"C:\Users\c1135\AppData\Roaming\Tencent\xwechat",
    r"C:\Users\c1135\AppData\Local\Tencent\xwechat",
    r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\cache",
]

print("=" * 78)
print("搜索微信客户端自身的缓存目录 (webview / radium / cache)")
print("=" * 78)

hits = []
scanned = 0
for base in roots:
    if not os.path.isdir(base):
        print(f"[跳过] {base} (不存在)")
        continue
    print(f"\n[扫描] {base}")
    for root, dirs, files in os.walk(base):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if st.st_size < 4096 or st.st_size > 200_000_000:
                continue
            scanned += 1
            try:
                with open(fp, 'rb') as f:
                    data = f.read(3_000_000)   # 每个文件最多读 3MB
            except Exception:
                continue
            found = [m.decode() for m in MARKERS if m in data]
            her = data.count(TARGET)
            if found or her > 0:
                hits.append((st.st_mtime, st.st_size, fp, found, her))

print(f"\n共扫描 {scanned} 个文件")
print(f"命中 {len(hits)} 个\n")

if hits:
    hits.sort(key=lambda x: x[0], reverse=True)
    print(f"{'时间':<20}{'MB':>8}{'她的wxid':>9}  命中标记 / 路径")
    print("-" * 100)
    for mt, sz, fp, found, her in hits[:40]:
        print(f"{datetime.fromtimestamp(mt):%m-%d %H:%M:%S}  {sz/1024/1024:>7.2f}{her:>9}  {','.join(found)[:30]:<32}{fp}")

    # 对含她 wxid 的文件, 抽取上下文看是否是朋友圈内容
    print("\n=== 含她 wxid 的文件内容抽样 ===")
    for mt, sz, fp, found, her in hits:
        if her == 0:
            continue
        try:
            with open(fp, 'rb') as f:
                data = f.read(5_000_000)
        except Exception:
            continue
        idx = data.find(TARGET)
        if idx < 0:
            continue
        ctx = data[max(0, idx-600): idx+600].decode('utf-8', errors='replace')
        print(f"\n  文件: {fp}")
        print(f"  她的wxid出现 {her} 次, 上下文:")
        print("  " + ctx.replace('\n', ' ')[:500])
        break

# 额外: 找微信缓存中最大的文件
print("\n=== 微信缓存目录中最大的 20 个文件 ===")
allf = []
for base in roots:
    if not os.path.isdir(base):
        continue
    for root, dirs, files in os.walk(base):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            allf.append((st.st_size, st.st_mtime, fp))
allf.sort(reverse=True)
for sz, mt, fp in allf[:20]:
    print(f"  {sz/1024/1024:>8.1f}MB  [{datetime.fromtimestamp(mt):%m-%d %H:%M}]  {fp}")
