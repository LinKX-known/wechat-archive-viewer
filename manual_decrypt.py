"""手动解密微信朋友圈V2格式图片"""
import sys, struct, os
from pathlib import Path
from Crypto.Cipher import AES

sys.stdout.reconfigure(encoding='utf-8')

# Keys extracted from WeChat memory
AES_KEY = b'055a4e970895d309'  # 16 bytes ASCII
XOR_KEY = 194  # 0xC2

V2_MAGIC = bytes([0x07, 0x08, 0x56, 0x32, 0x08, 0x07])

def decrypt_v2(data: bytes) -> bytes | None:
    """Decrypt a V2 format image container"""
    if len(data) < 14 or data[:6] != V2_MAGIC:
        return None

    # Parse header
    aes_size = struct.unpack('<I', data[6:10])[0]
    xor_size = struct.unpack('<I', data[10:14])[0]

    offset = 14
    result = bytearray()

    # AES-ECB segment
    if aes_size > 0 and offset + aes_size <= len(data):
        aes_data = data[offset:offset + aes_size]
        # Pad to 16-byte boundary if needed
        if len(aes_data) % 16 != 0:
            pad_len = 16 - (len(aes_data) % 16)
            aes_data_padded = aes_data + b'\x00' * pad_len
        else:
            aes_data_padded = aes_data

        try:
            cipher = AES.new(AES_KEY, AES.MODE_ECB)
            decrypted_aes = cipher.decrypt(aes_data_padded)
            # Remove PKCS7 padding
            pad_val = decrypted_aes[-1]
            if 1 <= pad_val <= 16 and all(b == pad_val for b in decrypted_aes[-pad_val:]):
                decrypted_aes = decrypted_aes[:-pad_val]
            result.extend(decrypted_aes[:aes_size])
        except Exception as e:
            print(f'    AES decrypt error: {e}')
            return None
        offset += aes_size

    # Plaintext segment (between AES and XOR)
    remaining = len(data) - offset - xor_size
    if remaining > 0:
        result.extend(data[offset:offset + remaining])
        offset += remaining

    # XOR segment
    if xor_size > 0 and offset + xor_size <= len(data):
        xor_data = data[offset:offset + xor_size]
        decrypted_xor = bytes([b ^ XOR_KEY for b in xor_data])
        result.extend(decrypted_xor)
        offset += xor_size

    output = bytes(result)

    # Trim at JPEG/PNG end marker (remove WeChat footer)
    if output[:2] == b'\xff\xd8':
        # Find JPEG end marker FF D9
        end_idx = output.rfind(b'\xff\xd9')
        if end_idx > 0:
            output = output[:end_idx + 2]
    elif output[:4] == b'\x89PNG':
        # Find PNG end marker IEND
        end_idx = output.rfind(b'IEND')
        if end_idx > 0:
            output = output[:end_idx + 8]  # IEND + CRC

    return output


# Test on sample files
wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')
sns_img_dir = wx_data / 'cache' / '2026-11' / 'Sns' / 'Img'
output_dir = Path(r'C:\Users\c1135\Desktop\WECHAT\test_decrypted')
output_dir.mkdir(exist_ok=True)

samples = [f for f in sorted(sns_img_dir.rglob('*')) if f.is_file() and f.stat().st_size > 1000][:10]

print(f'AES Key: {AES_KEY}')
print(f'XOR Key: {XOR_KEY} (0x{XOR_KEY:02x})')
print(f'Testing {len(samples)} files...\n')

success = 0
fail = 0

for f in samples:
    data = f.read_bytes()
    print(f'{f.name} ({len(data)} bytes)')

    # Parse header
    if data[:6] == V2_MAGIC:
        aes_size = struct.unpack('<I', data[6:10])[0]
        xor_size = struct.unpack('<I', data[10:14])[0]
        print(f'  V2: aes_size={aes_size}, xor_size={xor_size}, total={len(data)}, payload={14+aes_size+xor_size}')
    else:
        print(f'  Not V2 format: {data[:6].hex()}')
        fail += 1
        continue

    result = decrypt_v2(data)
    if result and len(result) > 100:
        if result[:2] == b'\xff\xd8':
            ext = '.jpg'
            fmt = 'JPEG'
        elif result[:4] == b'\x89PNG':
            ext = '.png'
            fmt = 'PNG'
        else:
            ext = '.bin'
            fmt = f'unknown({result[:4].hex()})'

        out_path = output_dir / f'{f.name}{ext}'
        out_path.write_bytes(result)
        print(f'  -> OK! {len(result)} bytes {fmt} -> {out_path.name}')
        success += 1
    else:
        print(f'  -> Failed (result={len(result) if result else 0} bytes)')
        fail += 1

print(f'\n=== Results: {success} success, {fail} failed out of {len(samples)} ===')
