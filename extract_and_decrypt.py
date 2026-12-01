"""使用 wechatauto-replica 提取图片密钥并解密朋友圈缓存图片"""
import sys, os, json
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

# Step 1: Try to detect image key from WeChat process memory
print('=== Step 1: Detecting image AES key from WeChat memory ===')
try:
    from wechatauto import MediaDownloader, WeChatDB
    db = WeChatDB()
    md = MediaDownloader(db)

    # Try to detect the key
    key_info = md.detect_image_key()
    print(f'Key detection result: {key_info}')

    if key_info and isinstance(key_info, dict):
        aes_key = key_info.get('aes_key') or key_info.get('image_key')
        xor_key = key_info.get('xor_key')
        print(f'AES key: {aes_key}')
        print(f'XOR key: {xor_key}')

        # Save keys for later use
        keys_file = Path(r'C:\Users\c1135\Desktop\WECHAT\backend\image_keys.json')
        keys_file.write_text(json.dumps(key_info, indent=2, default=str))
        print(f'Keys saved to {keys_file}')
    elif isinstance(key_info, str):
        print(f'Key (string): {key_info}')
        keys_file = Path(r'C:\Users\c1135\Desktop\WECHAT\backend\image_keys.json')
        keys_file.write_text(json.dumps({"image_key": key_info}, indent=2))
        print(f'Key saved to {keys_file}')
    else:
        print(f'Unexpected key type: {type(key_info)}')

except ImportError as e:
    print(f'Import error: {e}')
except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()

# Step 2: Try to decrypt a sample SNS cache image
print('\n=== Step 2: Testing decryption on sample SNS images ===')
try:
    from wechatauto import MediaDownloader, WeChatDB
    db = WeChatDB()
    md = MediaDownloader(db)

    wx_data = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5')
    sns_img_dir = wx_data / 'cache' / '2026-11' / 'Sns' / 'Img'

    # Get a sample file
    samples = [f for f in sorted(sns_img_dir.rglob('*')) if f.is_file() and f.stat().st_size > 5000][:3]

    output_dir = Path(r'C:\Users\c1135\Desktop\WECHAT\test_decrypted')
    output_dir.mkdir(exist_ok=True)

    for f in samples:
        print(f'\n  Trying: {f.name} ({f.stat().st_size} bytes)')
        try:
            # Try using MediaDownloader's decrypt method
            data = f.read_bytes()
            result = md.decrypt_image(data)
            if result:
                out_path = output_dir / f'{f.name}.jpg'
                out_path.write_bytes(result)
                print(f'  -> Decrypted! {len(result)} bytes -> {out_path}')
                # Check if valid image
                if result[:2] == b'\xff\xd8':
                    print(f'     Valid JPEG!')
                elif result[:4] == b'\x89PNG':
                    print(f'     Valid PNG!')
                else:
                    print(f'     Header: {result[:8].hex()}')
            else:
                print(f'  -> decrypt_image returned None')
        except Exception as e:
            print(f'  -> Error: {e}')

except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()
