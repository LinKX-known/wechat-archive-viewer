"""1) 把找到的旧副本转成快照(立刻恢复其中的数据)
   2) 全盘扫描含 'SnsTimeLine' 的明文库, 找更早的副本"""
import sys, sqlite3, gzip, json, os
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

SNAP_DIR = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\snapshots")
SNAP_DIR.mkdir(parents=True, exist_ok=True)

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

# ---------- 1. 收集所有已知明文副本的行 ----------
known = [
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db",      # 11973 / 50 (较旧)
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db",  # 当前
    r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5\sns__sns.db",
    r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db",
]

all_rows = {}   # tid -> dict
for path in known:
    p = Path(path)
    if not p.exists():
        continue
    try:
        conn = sqlite3.connect(path)
        conn.text_factory = bytes
        n = 0
        for tid, uname, content in conn.execute("SELECT tid, user_name, content FROM SnsTimeLine"):
            if tid not in all_rows:
                all_rows[tid] = {"tid": tid, "u": ds(uname), "c": ds(content)}
                n += 1
        conn.close()
        print(f"读取 {p.name}: 新增 {n} 行 (累计 {len(all_rows)})  [{path}]")
    except Exception as e:
        print(f"读取 {p.name} 失败: {str(e)[:60]}")

# ---------- 2. 写入快照 ----------
if all_rows:
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    out = SNAP_DIR / f"sns_rows_{ts}_recovered.jsonl.gz"
    with gzip.open(out, 'wt', encoding='utf-8', compresslevel=6) as f:
        for r in all_rows.values():
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\n已写入快照: {out.name} ({out.stat().st_size/1024/1024:.1f}MB, {len(all_rows)} 行)")

target = 'wxid_p3v8v0jx3ino21'
hers = sum(1 for r in all_rows.values() if r['u'] == target)
print(f"其中她的: {hers} 条")

# ---------- 3. 全盘扫描更早的明文副本 ----------
print("\n=== 扫描其他可能的明文副本 (寻找 'SnsTimeLine' 字节串) ===")
search_dirs = [
    r"C:\Users\c1135\Desktop",
    r"C:\Users\c1135\AppData\Local\Temp",
    r"C:\Users\c1135\Documents",
    r"C:\Users\c1135\AppData\Roaming",
]
hits = []
for base in search_dirs:
    for root, dirs, files in os.walk(base):
        # 避免进入过深/无关目录
        if any(x in root.lower() for x in ['node_modules', '.git', 'image_cache', 'snapshots']):
            continue
        for fn in files:
            if not (fn.endswith('.db') or fn.endswith('.sqlite')):
                continue
            fp = os.path.join(root, fn)
            try:
                sz = os.path.getsize(fp)
                if sz < 200_000:
                    continue
                with open(fp, 'rb') as fh:
                    head = fh.read(200_000)
                if b'SnsTimeLine' in head:
                    mt = datetime.fromtimestamp(os.path.getmtime(fp)).strftime('%m-%d %H:%M')
                    hits.append((fp, sz, mt))
            except Exception:
                continue

print(f"命中 {len(hits)} 个明文朋友圈库:")
for fp, sz, mt in sorted(hits, key=lambda x: x[2]):
    print(f"  [{mt}] {sz/1024/1024:6.1f}MB  {fp}")
