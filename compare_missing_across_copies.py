"""对比 17:30 / 17:48 / 当前 三份副本的"缺失条数", 判断缺失是否为长期状态"""
import sys, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'
dbs = [
    ("17:30 副本", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db"),
    ("17:48 备份", r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db"),
    ("当前库",     r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"),
]

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

for label, path in dbs:
    if not Path(path).exists():
        print(f"{label}: 不存在")
        continue
    conn = sqlite3.connect(path)
    conn.text_factory = bytes
    tl = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
    lo, hi = min(tl), max(tl)
    rows = conn.execute("SELECT tid, username FROM SnsTopItem_1").fetchall()
    missing = set()
    hers_present = 0
    for (u,) in conn.execute("SELECT user_name FROM SnsTimeLine").fetchall():
        if ds(u) == TARGET:
            hers_present += 1
    hers_missing = set()
    for tid, uname in rows:
        if not (lo <= tid <= hi):
            continue
        if tid in tl:
            continue
        missing.add(tid)
        if ds(uname) == TARGET:
            hers_missing.add(tid)
    conn.close()
    print(f"{label}:  现存她的={hers_present}  全库缺失={len(missing)}  她缺失={len(hers_missing)}")
