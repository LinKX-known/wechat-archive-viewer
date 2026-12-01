"""测试 wechatauto MomentDB 的完整朋友圈+图片解密流程"""
import sys, json, os
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

from wechatauto import WeChatDB, MomentDB, MediaDownloader

db = WeChatDB()
md_db = MomentDB(db)
media_dl = MediaDownloader(db)

# Detect key
key_info = media_dl.detect_image_key()
print(f'Key: {key_info}')

# Get moments
moments = md_db.get_moments(limit=10)
print(f'\nGot {len(moments)} moments')

output_dir = Path(r'C:\Users\c1135\Desktop\WECHAT\test_decrypted')
output_dir.mkdir(exist_ok=True)

total_imgs = 0
success_imgs = 0

for i, m in enumerate(moments):
    nick = m.get('nickname', '?')
    text = (m.get('content_desc') or '')[:40]
    images = m.get('images', [])
    videos = m.get('videos', [])
    create_time = m.get('create_time', 0)

    print(f'\n[{i}] {nick} ({create_time}): "{text}" | {len(images)} imgs, {len(videos)} vids')

    # Show all keys in the moment dict
    if i == 0:
        print(f'    Keys: {list(m.keys())}')

    for j, img in enumerate(images[:3]):
        total_imgs += 1
        # Show image info
        img_keys = list(img.keys())
        md5 = img.get('md5', '')
        url = img.get('url', '')
        size = img.get('size', 0)
        width = img.get('width', 0)
        height = img.get('height', 0)
        local_path = img.get('local_path', '')

        print(f'    img[{j}]: md5={md5[:16]}... size={size} dims={width}x{height} keys={img_keys}')

        if local_path:
            print(f'      local_path: {local_path}')
            p = Path(local_path)
            if p.exists():
                print(f'      EXISTS: {p.stat().st_size} bytes')
                try:
                    decrypted = media_dl.decrypt_image(str(p))
                    if decrypted:
                        out = output_dir / f'm_{i}_{j}.jpg'
                        out.write_bytes(decrypted)
                        is_jpg = decrypted[:2] == b'\xff\xd8'
                        print(f'      DECRYPTED: {len(decrypted)}b JPEG={is_jpg}')
                        success_imgs += 1
                except Exception as e:
                    print(f'      decrypt error: {e}')
            else:
                print(f'      NOT FOUND')
        else:
            # Try find_local_media
            try:
                found = md_db.find_local_media(md5, kind='image', size=size, width=width, height=height)
                if found:
                    print(f'      find_local_media: {found}')
                    data = Path(found).read_bytes()
                    decrypted = media_dl.decrypt_image(found)
                    if decrypted:
                        out = output_dir / f'm_{i}_{j}.jpg'
                        out.write_bytes(decrypted)
                        is_jpg = decrypted[:2] == b'\xff\xd8'
                        print(f'      DECRYPTED: {len(decrypted)}b JPEG={is_jpg}')
                        success_imgs += 1
                else:
                    print(f'      find_local_media: None (not in cache)')
            except Exception as e:
                print(f'      find_local_media error: {e}')

    for j, vid in enumerate(videos[:2]):
        print(f'    vid[{j}]: {json.dumps(vid, ensure_ascii=False, default=str)[:200]}')

print(f'\n=== Results: {success_imgs}/{total_imgs} images decrypted ===')
