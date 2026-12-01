import sys, os
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

paths = [
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db",
    r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db",
    r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5\sns__sns.db",
]

for p in paths:
    if not os.path.exists(p):
        print("MISSING:", p)
        continue
    st = os.stat(p)
    with open(p, 'rb') as f:
        head = f.read(4096)
        f.seek(0)
        blob = f.read(600000)
    mt = datetime.fromtimestamp(st.st_mtime).strftime('%H:%M:%S')
    is_sqlite = b'SQLite format 3' in head
    has_marker = b'SnsTimeLine' in blob
    print(p)
    print(f"   size={st.st_size/1024/1024:.1f}MB mtime={mt}")
    print(f"   head16={head[:16]!r}  isSQLite={is_sqlite}  hasMarker={has_marker}")
