"""检查手机缓存提取的 44 个图片是照片还是UI素材"""
import sys
from pathlib import Path
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC = Path(r"C:\Users\c1135\Desktop\朋友圈照片\手机缓存提取")
files = sorted([f for f in SRC.iterdir() if f.is_file()])
print(f"共 {len(files)} 个\n")
print(f"{'文件':<44}{'尺寸':>14}{'模式':>8}{'KB':>8}  判定")
print("-" * 88)
photos = 0
ui = 0
for f in files:
    try:
        with Image.open(f) as im:
            w, h = im.size
            mode = im.mode
        kb = f.stat().st_size / 1024
        # 判定: 长边 > 500 且 宽高比接近照片 视为照片候选
        is_photo = max(w, h) >= 500 and min(w, h) >= 300
        if is_photo:
            photos += 1
            judge = '可能是照片'
        else:
            ui += 1
            judge = 'UI素材/图标/表情'
        print(f"{f.name[:44]:<44}{w}x{h:<9}{mode:>8}{kb:>8.0f}  {judge}")
    except Exception as e:
        print(f"{f.name[:44]:<44}  读取失败 {e}")

print("-" * 88)
print(f"疑似照片: {photos}")
print(f"UI素材:   {ui}")
