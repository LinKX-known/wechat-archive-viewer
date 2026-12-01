"""分析并解密微信朋友圈本地缓存图片"""
import sys, os
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')
sns_img_dir = wx_data / 'cache' / '2026-11' / 'Sns' / 'Img'

# Get a few sample files
samples = []
for f in sorted(sns_img_dir.rglob('*')):
    if f.is_file() and f.stat().st_size > 5000:
        samples.append(f)
    if len(samples) >= 5:
        break

print(f'=== Analyzing {len(samples)} sample SNS cache images ===\n')

for f in samples:
    data = f.read_bytes()
    print(f'File: {f.relative_to(wx_data)}')
    print(f'  Size: {len(data)} bytes')
    print(f'  First 32 bytes hex: {data[:32].hex()}')
    print(f'  Header: {data[:8]}')

    # Check if it's a known format
    if data[:2] == b'\xff\xd8':
        print('  -> Standard JPEG (not encrypted!)')
    elif data[:4] == b'\x89PNG':
        print('  -> Standard PNG (not encrypted!)')
    elif data[:4] == b'RIFF':
        print('  -> WebP/RIFF')
    else:
        # Try XOR decryption with common keys
        # WeChat 4.x often uses a simple XOR or the first byte as key indicator
        header_byte = data[0]
        print(f'  -> Encrypted? Header byte: 0x{header_byte:02x}')

        # Try XOR with single byte to see if we get JPEG/PNG
        for xor_key in range(256):
            decrypted_header = bytes([b ^ xor_key for b in data[:4]])
            if decrypted_header[:2] == b'\xff\xd8':
                print(f'  -> XOR key 0x{xor_key:02x} produces JPEG header!')
                # Verify by decrypting more
                test = bytes([b ^ xor_key for b in data[:100]])
                print(f'     Decrypted first 16: {test[:16].hex()}')
                break
            elif decrypted_header[:4] == b'\x89PNG':
                print(f'  -> XOR key 0x{xor_key:02x} produces PNG header!')
                test = bytes([b ^ xor_key for b in data[:100]])
                print(f'     Decrypted first 16: {test[:16].hex()}')
                break
        else:
            # Not simple single-byte XOR. Try other patterns.
            # Maybe it's a custom container format
            # Check if bytes 4-8 look like a size field
            import struct
            possible_size = struct.unpack('<I', data[4:8])[0]
            print(f'  -> Bytes 4-8 as uint32 LE: {possible_size} (file size: {len(data)})')

            # Check if there's a JPEG/PNG signature anywhere in the first 256 bytes
            for offset in range(min(256, len(data) - 4)):
                if data[offset:offset+2] == b'\xff\xd8':
                    print(f'  -> Found JPEG signature at offset {offset}')
                    print(f'     Context: {data[max(0,offset-4):offset+20].hex()}')
                    break
                elif data[offset:offset+4] == b'\x89PNG':
                    print(f'  -> Found PNG signature at offset {offset}')
                    break

    print()

# Also check: maybe the encryption key is stored somewhere
# Check config files
print('=== Checking config files for image keys ===')
config_dir = wx_data / 'config'
if config_dir.exists():
    for f in config_dir.iterdir():
        if f.is_file():
            print(f'  {f.name} ({f.stat().st_size} bytes)')
            if f.stat().st_size < 10000:
                try:
                    content = f.read_text(errors='replace')[:500]
                    if 'key' in content.lower() or 'xor' in content.lower() or 'aes' in content.lower():
                        print(f'    Contains key-related content: {content[:200]}')
                except:
                    pass
