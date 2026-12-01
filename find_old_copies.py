"""遍历本机所有 sns.db 相关副本, 对比行数与她的条数, 找可恢复的旧数据"""
import sys, sqlite3, os
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

target = 'wxid_p3v8v0jx3ino21'
cands = [
    r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5\sns__sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db",
    r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db",
    r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db",
    r"C:\Users\c1135\Documents\WeChat Files\wxid_61tq2ot2i6q622\Msg\Sns.db",
    r"C:\Users\c1135\Documents\xwechat_files\wxid_q5afml2z1y9022_4b6a\db_storage\sns\sns.db",
    r"C:\Users\c1135\Documents\xwechat_files\wxid_fr0fhui73ybp22_baa6\db_storage\sns\sns.db",
]

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

print(f"{'文件':<62}{'总行':>8}{'她的条数':>8}  说明")
print("-" * 100)
results = []
for c in cands:
    p = Path(c)
    if not p.exists():
        continue
    size_mb = p.stat().st_size / 1024 / 1024
    from datetime import datetime
    mt = datetime.fromtimestamp(p.stat().st_mtime).strftime('%H:%M')
    try:
        conn = sqlite3.connect(f"file:{c}?mode=ro", uri=True, timeout=5)
        conn.text_factory = bytes
        tables = [t[0].decode('utf-8', 'replace') if isinstance(t[0], bytes) else t[0]
                  for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        if 'SnsTimeLine' not in tables:
            conn.close()
            print(f"{p.name:<62}{'—':>8}{'—':>8}  非朋友圈库(表:{len(tables)}) [{mt}]")
            continue
        total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        hers = 0
        for (uname,) in conn.execute("SELECT user_name FROM SnsTimeLine").fetchall():
            if ds(uname) == target:
                hers += 1
        conn.close()
        results.append((c, total, hers, mt, size_mb))
        print(f"{p.name:<62}{total:>8}{hers:>8}  {size_mb:.1f}MB [{mt}]")
    except Exception as e:
        print(f"{p.name:<62}{'ERR':>8}{'':>8}  {str(e)[:40]} [{mt}]")

print("\n=== 结论 ===")
if results:
    best = max(results, key=lambda x: x[2])
    print(f"她条数最多的一份: {best[2]} 条  <- {best[0]}")
    print(f"当前在用: 48 条")
    if best[2] > 48:
        print(f"*** 可恢复 {best[2]-48} 条! 文件: {best[0]} ***")
    else:
        print("所有副本都不超过 48 条 —— 磁盘上没有更早的完整副本")
