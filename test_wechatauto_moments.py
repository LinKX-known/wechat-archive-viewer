"""测试 wechatauto-replica 的 MomentDB 朋友圈图片解密"""
import sys, json
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

try:
    from wechatauto import WeChatDB, MomentDB, MediaDownloader

    db = WeChatDB()
    md_db = MomentDB(db)
    media_dl = MediaDownloader(db)

    # Detect image key
    key_info = media_dl.detect_image_key()
    print(f'Key info: {key_info}')

    # Get moments with images
    moments = md_db.get_moments(limit=5)
    print(f'\nGot {len(moments)} moments')

    for i, m in enumerate(moments):
        nick = m.get('nickname', '?')
        text = (m.get('content_desc') or '')[:50]
        images = m.get('images', [])
        print(f'\n  [{i}] {nick}: "{text}" ({len(images)} images)')

        for j, img in enumerate(images[:2]):
            print(f'    img[{j}]: {json.dumps(img, ensure_ascii=False, default=str)[:200]}')

            # Try to get the local file path
            local_path = img.get('local_path') or img.get('path') or img.get('dat_path')
            if local_path:
                print(f'    local_path: {local_path}')
                p = Path(local_path)
                if p.exists():
                    data = p.read_bytes()
                    print(f'    file exists: {len(data)} bytes, header={data[:6].hex()}')

                    # Try decrypt
                    try:
                        decrypted = media_dl.decrypt_image(str(p))
                        if decrypted:
                            out = Path(r'C:\Users\c1135\Desktop\WECHAT\test_decrypted') / f'moment_{i}_{j}.jpg'
                            out.write_bytes(decrypted)
                            is_jpg = decrypted[:2] == b'\xff\xd8'
                            print(f'    DECRYPTED: {len(decrypted)} bytes, JPEG={is_jpg} -> {out.name}')
                    except Exception as e:
                        print(f'    decrypt error: {e}')
                else:
                    print(f'    file NOT found')

except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()
