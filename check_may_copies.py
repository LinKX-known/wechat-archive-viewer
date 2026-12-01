"""逐份副本检查: 她的五一(5月1-6日)朋友圈在不在"""
import sys, sqlite3, re
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'

copies = [
    ("17:30 最老副本", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db"),
    ("17:30 项目根副本", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"),
]
# 补上所有已知
import glob, os
extra = [
    r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5\sns__sns.db",
    r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db.old",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db.pre_restore",
]
for e in extra:
    if os.path.exists(e):
        copies.append((os.path.basename(e), e))

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

may_start = int(datetime(2026, 5, 1).timestamp())
may_end = int(datetime(2026, 5, 8).timestamp())

print("=" * 78)
print("检查每份副本: 她的五一朋友圈(2026-05-01 ~ 05-07)")
print("=" * 78)

best = None
for label, path in copies:
    if not os.path.exists(path):
        continue
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        conn.text_factory = bytes
        total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        her_total = 0
        her_may = []
        qingdao_hers = 0
        for tid, uname, content in conn.execute("SELECT tid, user_name, content FROM SnsTimeLine"):
            s = ds(content)
            u = ds(uname)
            if u == TARGET:
                her_total += 1
                m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
                ts = int(m.group(1)) if m else 0
                if may_start <= ts < may_end:
                    dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,50})', s[m.end():] if m else s)
                    desc = (dm.group(1).split('<')[0] if dm else '').strip()
                    her_may.append((ts, desc))
                if '青岛' in s:
                    qingdao_hers += 1
        conn.close()
        st = os.stat(path)
        mt = datetime.fromtimestamp(st.st_mtime).strftime('%H:%M:%S')
        print(f"\n[{label}] 修改 {mt}")
        print(f"  总行数 {total}, 她的 {her_total}, 她五一期间 {len(her_may)}, 她帖含'青岛' {qingdao_hers}")
        for ts, desc in sorted(her_may, reverse=True):
            print(f"    {datetime.fromtimestamp(ts):%Y-%m-%d %H:%M}  {desc[:45]}")
        if best is None or her_total > best[1]:
            best = (label, her_total, len(her_may), path)
    except Exception as e:
        print(f"\n[{label}] 读取失败: {str(e)[:60]}")

print("\n" + "=" * 78)
if best:
    print(f"她条数最多的副本: {best[0]} — 她 {best[1]} 条, 五一期间 {best[2]} 条")
    print(f"  {best[3]}")
print("=" * 78)

# 额外: 在所有副本里找 2026-05-01~05-07 之间、作者是她、含图片的帖子
print("\n=== 全副本扫描: 2026-05-01~05-07 她发的所有帖子 ===")
seen = set()
for label, path in copies:
    if not os.path.exists(path):
        continue
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        conn.text_factory = bytes
        for tid, uname, content in conn.execute("SELECT tid, user_name, content FROM SnsTimeLine"):
            s = ds(content)
            if ds(uname) != TARGET:
                continue
            m = re.search(r'<createTime>(\d{9,11})</createTime>', s)
            if not m:
                continue
            ts = int(m.group(1))
            if may_start <= ts < may_end:
                if tid in seen:
                    continue
                seen.add(tid)
                dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,60})', s[m.end():])
                desc = (dm.group(1).split('<')[0] if dm else '').strip()
                nimg = s.count('<url>')
                print(f"  [{label}] {datetime.fromtimestamp(ts):%Y-%m-%d %H:%M} 图{nimg}  tid={tid}  {desc[:40]}")
        conn.close()
    except Exception:
        pass
print(f"共 {len(seen)} 条")
