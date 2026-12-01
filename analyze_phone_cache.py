"""分析从手机微信缓存拉下来的文件: 识别真实图片/视频, 尝试解密微信加密图片"""
import sys, os, shutil
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC = Path(r"C:\Users\c1135\Desktop\WECHAT\phone_cache")
OUT = Path(r"C:\Users\c1135\Desktop\朋友圈照片\手机缓存提取")

def sniff(b: bytes) -> str:
    if b[:3] == b'\xff\xd8\xff': return 'jpeg'
    if b[:8] == b'\x89PNG\r\n\x1a\n': return 'png'
    if b[:6] in (b'GIF87a', b'GIF89a'): return 'gif'
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP': return 'webp'
    if b[4:8] == b'ftyp': return 'mp4'
    if b[:4] == b'\x1a\x45\xdf\xa3': return 'webm'
    if b[:3] == b'\xff\xd8\xff' or b[:2] == b'\xff\xd8': return 'jpeg'
    return ''

def wx_decrypt(raw: bytes):
    """微信安卓图片常见加密: 首字节为 XOR key, 或尾部附加; 尝试几种方式"""
    results = []
    if len(raw) < 16:
        return results
    # 方式1: 单字节 XOR (key = 第一个字节), 常见于 Android 微信 .dat
    key = raw[0]
    if key != 0:
        d = bytes((b ^ key) for b in raw)
        if sniff(d):
            results.append(('xor_first', d))
    # 方式2: 前 1 字节是 key, 后面是数据
    if key != 0:
        d2 = bytes((b ^ key) for b in raw[1:])
        if sniff(d2):
            results.append(('xor_skip1', d2))
    # 方式3: 头部 0x07 0x08 56 32 (V2 本地朋友圈格式) —— 这里只标记不处理
    if raw[:4] == b'\x07\x08\x56\x32':
        results.append(('v2_moments', raw))
    return results

files = sorted([f for f in SRC.rglob('*') if f.is_file()])
print(f"待分析文件: {len(files)}")
OUT.mkdir(parents=True, exist_ok=True)

stats = {'plain': 0, 'decrypted': 0, 'unknown': 0, 'v2': 0}
ext_map = {'jpeg': '.jpg', 'png': '.png', 'gif': '.gif', 'webp': '.webp',
           'mp4': '.mp4', 'webm': '.webm'}

for f in files:
    try:
        raw = f.read_bytes()
    except Exception as e:
        print(f"  读取失败 {f.name}: {e}")
        continue
    kind = sniff(raw)
    if kind:
        dst = OUT / (f.name.replace('.', '_') + ext_map.get(kind, '.bin'))
        shutil.copy2(f, dst)
        stats['plain'] += 1
        print(f"  [直接]{kind:5s} {len(raw):>9,}B  {f.name}")
        continue

    cands = wx_decrypt(raw)
    saved = False
    for tag, data in cands:
        k = sniff(data)
        if k and k != 'v2_moments':
            dst = OUT / (f"{f.name}_{tag}{ext_map.get(k,'.bin')}")
            dst.write_bytes(data)
            stats['decrypted'] += 1
            print(f"  [解密]{k:5s} {len(data):>9,}B  {f.name} ({tag})")
            saved = True
            break
        if tag == 'v2_moments':
            stats['v2'] += 1
            print(f"  [V2朋友圈格式] {len(raw):>9,}B  {f.name}")
            saved = True
    if not saved:
        stats['unknown'] += 1
        head = raw[:16].hex() if raw else ''
        print(f"  [无法识别] {len(raw):>9,}B  {f.name}  head={head}")

print("\n" + "=" * 60)
print("统计")
print("=" * 60)
for k, v in stats.items():
    print(f"  {k}: {v}")
got = list(OUT.glob('*'))
print(f"\n提取到: {len(got)} 个文件 -> {OUT}")
