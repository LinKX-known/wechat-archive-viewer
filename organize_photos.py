"""把恢复的图片全部整理到桌面的新文件夹, 并生成预览图便于快速浏览"""
import sys, os, shutil, json
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC = Path(r"C:\Users\c1135\Desktop\恢复的图片")
DST = Path(r"C:\Users\c1135\Desktop\朋友圈照片")
PREVIEW = DST / "预览图"

print("=" * 68)
print("整理朋友圈照片到桌面新文件夹")
print("=" * 68)

if not SRC.exists():
    print(f"源目录不存在: {SRC}")
    raise SystemExit(1)

DST.mkdir(parents=True, exist_ok=True)

# 1) 移动所有图片
imgs = [f for f in SRC.iterdir() if f.is_file() and f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.gif', '.webp')]
print(f"\n找到 {len(imgs)} 张图片待整理")

moved = 0
for f in imgs:
    target = DST / f.name
    if target.exists():
        continue
    shutil.move(str(f), str(target))
    moved += 1
print(f"已移动 {moved} 张")

# 2) 移动清单和说明
for extra in ('_清单.json', '_说明.md'):
    s = SRC / extra
    if s.exists():
        shutil.move(str(s), str(DST / extra))
        print(f"已移动 {extra}")

# 3) 清理空目录
try:
    if SRC.exists() and not any(SRC.iterdir()):
        SRC.rmdir()
        print(f"已删除空目录: {SRC}")
except Exception as e:
    print(f"清理目录失败: {e}")

# 4) 统计
all_files = [f for f in DST.iterdir() if f.is_file()]
total_size = sum(f.stat().st_size for f in all_files)
print(f"\n目标目录: {DST}")
print(f"  文件数: {len(all_files)}")
print(f"  总大小: {total_size/1024/1024:.1f} MB")

# 5) 生成预览图 (联系表)
print("\n生成预览图 ...")
try:
    from PIL import Image, ImageDraw
    PREVIEW.mkdir(exist_ok=True)
    imgs = sorted([f for f in DST.iterdir() if f.is_file() and f.suffix.lower() in ('.jpg', '.jpeg', '.png')])
    THUMB = 160
    COLS, ROWS = 10, 10
    PER_SHEET = COLS * ROWS
    sheets = 0
    for start in range(0, len(imgs), PER_SHEET):
        chunk = imgs[start:start + PER_SHEET]
        sheet = Image.new('RGB', (COLS * THUMB, ROWS * THUMB), (28, 30, 36))
        draw = ImageDraw.Draw(sheet)
        for i, f in enumerate(chunk):
            r, c = divmod(i, COLS)
            x, y = c * THUMB, r * THUMB
            try:
                with Image.open(f) as im:
                    im.thumbnail((THUMB, THUMB))
                    ox = x + (THUMB - im.width) // 2
                    oy = y + (THUMB - im.height) // 2
                    if im.mode != 'RGB':
                        im = im.convert('RGB')
                    sheet.paste(im, (ox, oy))
                draw.rectangle([x, y, x + THUMB - 1, y + THUMB - 1], outline=(60, 62, 70))
            except Exception:
                draw.rectangle([x + 4, y + 4, x + THUMB - 4, y + THUMB - 4], outline=(90, 90, 90))
        sheets += 1
        out = PREVIEW / f"预览_{sheets:02d}.jpg"
        sheet.save(out, 'JPEG', quality=82)
        print(f"  生成 {out.name}  ({len(chunk)} 张)")
    print(f"预览图 {sheets} 张 -> {PREVIEW}")
except ImportError:
    print("  Pillow 不可用, 跳过预览图")
except Exception as e:
    print(f"  预览图生成失败: {e}")

print("\n完成")
