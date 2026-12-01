"""正确的V2格式解密 - 基于 wechatauto-replica 源码"""
import sys, struct, os
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

sys.stdout.reconfigure(encoding='utf-8')

AES_KEY = b'055a4e970895d309'
XOR_KEY = 194  # 0xC2
V2_MAGIC = b"\x07\x08\x56\x32\x08\x07"

def aligned_aes_block_size(aes_size: int) -> int:
    return aes_size + (16 - aes_size % 16) if aes_size % 16 else aes_size + 16

def strip_container_footer(data: bytes) -> tuple:
    """Trim at JPEG/PNG end marker, return (data, footer_bytes_removed)"""
    if data[:2] == b'\xff\xd8':
        idx = data.rfind(b'\xff\xd9')
        if idx > 0 and idx < len(data) - 2:
            return data[:idx+2], len(data) - idx - 2
    elif data[:4] == b'\x89PNG':
        idx = data.rfind(b'IEND')
        if idx > 0:
            end = idx + 8
            if end < len(data):
                return data[:end], len(data) - end
    return data, 0

def decrypt_v2(data: bytes) -> bytes | None:
    if len(data) < 31 or data[:6] != V2_MAGIC:
        return None

    aes_size, xor_size = struct.unpack_from("<LL", data, 6)
    aes_blk = aligned_aes_block_size(aes_size)

    off = 15  # 6(sig) + 4(aes_size) + 4(xor_size) + 1(pad)
    aes_data = data[off: off + aes_blk]
    off += aes_blk
    raw_data = data[off: len(data) - xor_size]
    xor_data = data[len(data) - xor_size:]

    # AES-ECB decrypt
    dec = Cipher(algorithms.AES(AES_KEY), modes.ECB()).decryptor()
    pt = dec.update(aes_data) + dec.finalize()

    # Remove PKCS7 padding
    pad = pt[-1] if pt else 0
    if 1 <= pad <= 16 and all(b == pad for b in pt[-pad:]):
        pt = pt[:-pad]

    out = pt + raw_data + bytes(b ^ (XOR_KEY & 0xFF) for b in xor_data)
    out, footer = strip_container_footer(out)
    return out


# Test
wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')
sns_img_dir = wx_data / 'cache' / '2026-11' / 'Sns' / 'Img'
output_dir = Path(r'C:\Users\c1135\Desktop\WECHAT\test_decrypted')
output_dir.mkdir(exist_ok=True)

# Clear old test files
for f in output_dir.glob('*'):
    f.unlink()

samples = [f for f in sorted(sns_img_dir.rglob('*')) if f.is_file() and f.stat().st_size > 1000][:10]

print(f'AES Key: {AES_KEY}')
print(f'XOR Key: {XOR_KEY} (0x{XOR_KEY:02x})')
print(f'Testing {len(samples)} files...\n')

success = 0
for f in samples:
    data = f.read_bytes()
    aes_size, xor_size = struct.unpack_from("<LL", data, 6)
    print(f'{f.name} ({len(data)}b, aes={aes_size}, xor={xor_size})')

    result = decrypt_v2(data)
    if result and len(result) > 100:
        if result[:2] == b'\xff\xd8':
            ext, fmt = '.jpg', 'JPEG'
        elif result[:4] == b'\x89PNG':
            ext, fmt = '.png', 'PNG'
        elif result[:4] == b'RIFF':
            ext, fmt = '.webp', 'WebP'
        else:
            ext, fmt = '.bin', f'unknown({result[:4].hex()})'

        out_path = output_dir / f'{f.name}{ext}'
        out_path.write_bytes(result)
        ok = '✅' if fmt != 'unknown' else '❓'
        print(f'  {ok} {len(result)}b {fmt}')
        if fmt != 'unknown':
            success += 1
    else:
        print(f'  ❌ Failed')

print(f'\n=== {success}/{len(samples)} valid images ===')
