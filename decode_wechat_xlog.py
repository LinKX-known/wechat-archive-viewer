"""尝试解压微信 xlog (zstd/zlib), 搜索朋友圈载荷"""
import sys, os, zlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

TARGET = b'wxid_p3v8v0jx3ino21'
MARKERS = [b'<SnsDataItem', b'<contentDesc>', b'<createTime>', TARGET]

try:
    import zstandard as zstd
    print("zstandard 可用")
    ZSTD_OK = True
except ImportError:
    print("zstandard 不可用, 尝试 pip 安装...")
    import subprocess
    r = subprocess.run([sys.executable, '-m', 'pip', 'install', 'zstandard', '-q'],
                       capture_output=True, timeout=180)
    print(f"  pip 返回码: {r.returncode}")
    try:
        import zstandard as zstd
        print("  zstandard 安装成功")
        ZSTD_OK = True
    except ImportError:
        print("  zstandard 仍不可用")
        ZSTD_OK = False

log_dir = Path(r"C:\Users\c1135\AppData\Roaming\Tencent\xwechat\log")
targets = ['mm_20261201.xlog', 'mm_20261130.xlog', 'mm_20261129.xlog']

# xlog magic
MAGICS = {
    0x03: 'no_compress', 0x06: 'no_compress1', 0x07: 'no_compress2',
    0x04: 'compress_zlib', 0x05: 'compress_zlib1', 0x08: 'compress_zstd_rsa',
}

for name in targets:
    fp = log_dir / name
    if not fp.exists():
        continue
    size = fp.stat().st_size
    print(f"\n{'='*70}\n{name} ({size/1024/1024:.1f}MB)\n{'='*70}")

    with open(fp, 'rb') as f:
        head = f.read(16)
    print(f"  文件头: {head[:16].hex()}  magic=0x{head[0]:02x} ({MAGICS.get(head[0],'unknown')})")

    # 方法1: 找 zstd frame magic, 逐个尝试解压
    if ZSTD_OK:
        with open(fp, 'rb') as f:
            data = f.read()
        ZMAGIC = b'\x28\xb5\x2f\xfd'
        positions = []
        start = 0
        while True:
            i = data.find(ZMAGIC, start)
            if i < 0:
                break
            positions.append(i)
            start = i + 4
            if len(positions) > 3000:
                break
        print(f"  zstd frame 候选位置: {len(positions)} 个")

        dctx = zstd.ZstdDecompressor()
        hit_count = 0
        total_out = 0
        hits = {m: 0 for m in MARKERS}
        samples = []
        for pos in positions[:400]:
            try:
                chunk = data[pos:pos + 2_000_000]
                out = dctx.decompress(chunk, max_output_size=8_000_000)
            except Exception:
                try:
                    dobj = dctx.decompressobj()
                    out = dobj.decompress(data[pos:pos + 2_000_000])
                except Exception:
                    continue
            total_out += len(out)
            for m in MARKERS:
                c = out.count(m)
                if c:
                    hits[m] += c
                    if len(samples) < 3:
                        idx = out.find(m)
                        samples.append(out[max(0, idx-300): idx+900])
        print(f"  解压输出总计: {total_out/1024/1024:.1f}MB")
        for m, c in hits.items():
            print(f"    {m.decode('utf-8','replace')}: {c} 次")
        for s in samples:
            print(f"\n  样本片段: {s.decode('utf-8','replace')[:600]}")

    # 方法2: 尝试 zlib
    with open(fp, 'rb') as f:
        data = f.read(8_000_000)
    zlib_hits = 0
    for off in range(0, min(len(data) - 100, 3_000_000), 1000):
        try:
            out = zlib.decompressobj().decompress(data[off:off+200_000])
            if len(out) > 1000:
                zlib_hits += 1
                for m in MARKERS:
                    if m in out:
                        print(f"  ★ zlib@{off}: 命中 {m}")
        except Exception:
            pass
    print(f"  zlib 尝试: {zlib_hits} 个可解压块")
