"""检查剩余候选文件里是否有朋友圈数据(含她 wxid 或 SnsTimeLine)"""
import sys, os, gzip
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

target = b'wxid_p3v8v0jx3ino21'
marker = b'SnsTimeLine'

cands = [
    r"C:\Users\c1135\AppData\Local\Temp\442a16aa-826c-4286-9224-7340a7ea4328.tmp",
    r"C:\Users\c1135\AppData\Local\Temp\d9cb3f82-2d88-4926-960d-0455c2c566e3.tmp",
    r"C:\Users\c1135\AppData\Roaming\Tencent\xwechat\radium\web\profiles\multitab_8fe5294d72575a7fcd530f3083827457\blob_storage\e74be6a7-64d4-49a5-a69a-4fd946acbe31\0",
    r"C:\Users\c1135\AppData\Roaming\Tencent\xwechat\radium\web\profiles\multitab_8fe5294d72575a7fcd530f3083827457\blob_storage\e74be6a7-64d4-49a5-a69a-4fd946acbe31\1",
    r"C:\Users\c1135\AppData\Roaming\Tencent\xwechat\radium\web\profiles\multitab_8fe5294d72575a7fcd530f3083827457\blob_storage\e74be6a7-64d4-49a5-a69a-4fd946acbe31\2",
    r"C:\Users\c1135\AppData\Roaming\Tencent\Androws\db\bc_0WIN0GIA035UNMF7_0e.db",
]

for c in cands:
    p = Path(c)
    if not p.exists():
        continue
    try:
        data = p.read_bytes()
    except Exception as e:
        print(f"读取失败 {p.name}: {e}")
        continue
    has_marker = marker in data
    her_cnt = data.count(target)
    print(f"{p.name[:40]:42s} {len(data)/1024/1024:6.1f}MB  SnsTimeLine={has_marker}  她的wxid出现={her_cnt}")

# 额外: 扫描 C:\Windows\Temp
print("\n=== C:\\Windows\\Temp 下 >1MB 的 .db/.tmp ===")
wt = Path(r"C:\Windows\Temp")
if wt.exists():
    n = 0
    for r, d, fs in os.walk(wt):
        for f in fs:
            fp = os.path.join(r, f)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if st.st_size < 1_000_000:
                continue
            try:
                head = open(fp, 'rb').read(300_000)
            except Exception:
                continue
            if marker in head or target in head:
                print(f"  命中: {fp} ({st.st_size/1024/1024:.1f}MB)")
                n += 1
    print(f"  命中 {n} 个")
