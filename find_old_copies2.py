import sys, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

target = 'wxid_p3v8v0jx3ino21'
files = [
    r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5\sns__sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db",
    r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db",
]

def ds(v):
    return v.decode('utf-8', errors='replace') if isinstance(v, bytes) else (v or '')

for c in files:
    p = Path(c)
    if not p.exists():
        continue
    print(f"\n=== {p.name} ({p.stat().st_size/1024/1024:.1f}MB) ===")
    try:
        conn = sqlite3.connect(c)
        conn.text_factory = bytes
        raw_tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        names = [ds(t[0]) for t in raw_tables]
        print("  表:", names)
        tl_name = None
        for n in names:
            if n.strip().lower() == 'snsttimeline' or n.strip().lower() == 'snstimeline':
                tl_name = n
        if tl_name is None:
            # 尝试任意包含 timeline 的表
            for n in names:
                if 'timeline' in n.lower():
                    tl_name = n
                    break
        if tl_name is None:
            print("  找不到时间线表")
            conn.close()
            continue
        print(f"  使用表: {tl_name}")
        total = conn.execute(f'SELECT COUNT(*) FROM "{tl_name}"').fetchone()[0]
        hers = 0
        for (uname,) in conn.execute(f'SELECT user_name FROM "{tl_name}"').fetchall():
            if ds(uname) == target:
                hers += 1
        print(f"  总行数: {total}, 她的: {hers}")
        conn.close()
    except Exception as e:
        print("  ERR:", str(e)[:80])
