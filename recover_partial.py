"""针对她 19 条已消失的动态, 挖出残存的评论/点赞
   同时确认聊天库里是否有她的会话
"""
import sys, sqlite3
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DEC = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
A1 = 'wxid_p3v8v0jx3ino21'
A2 = 'wxid_dgcwvqv9jbxe19'

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8', errors='replace')
        except Exception: return f"<bin{len(v)}>"
    return v

sns = DEC / 'sns' / 'sns.db'
conn = sqlite3.connect(f"file:{sns}?mode=ro", uri=True, timeout=8)
conn.text_factory = bytes

present = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
lo, hi = min(present), max(present)

# 她的 19 条消失动态
gone = []
for tid, uname, ct in conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1"):
    u = ds(uname)
    if u not in (A1, A2):
        continue
    if not (lo <= tid <= hi):
        continue
    if tid in present:
        continue
    gone.append((tid, u, ct))

# 去重
seen = set()
gone_u = []
for tid, u, ct in gone:
    if tid in seen:
        continue
    seen.add(tid)
    gone_u.append((tid, u, ct))

print("=" * 76)
print(f"她({A1}/{A2}) 已消失的动态: {len(gone_u)} 条")
print("=" * 76)
for tid, u, ct in sorted(gone_u, key=lambda x: x[2] or 0, reverse=True):
    t = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M') if ct else '?'
    print(f"  {t}  tid={tid}  ({'3ino21' if u==A1 else 'jbxe19'})")

# 查这些 tid 的评论/点赞
print("\n" + "=" * 76)
print("这些动态残存的评论/点赞")
print("=" * 76)
total_msgs = 0
for tid, u, ct in gone_u:
    msgs = conn.execute("""
        SELECT type, from_username, from_nickname, content, create_time
        FROM SnsMessage_tmp3 WHERE feed_id=?
    """, (tid,)).fetchall()
    if not msgs:
        continue
    t = datetime.fromtimestamp(ct).strftime('%Y-%m-%d') if ct else '?'
    print(f"\n★ {t} tid={tid}  —— 残存 {len(msgs)} 条互动:")
    for typ, fu, fn, content, mct in msgs:
        kind = '点赞' if ds(typ) == 1 or typ == 1 else ('评论' if typ == 2 else f'type{typ}')
        tt = datetime.fromtimestamp(mct).strftime('%m-%d %H:%M') if mct else '?'
        print(f"    {tt} {kind}  {ds(fn) or ds(fu)}: {ds(content)[:70]}")
        total_msgs += 1
print(f"\n共找到残存互动 {total_msgs} 条")

# 也查她作为收件人(to_username=ME)的互动
print("\n" + "=" * 76)
print("统计: 全库指向已消失帖子的互动, 按类型分布")
print("=" * 76)
from collections import Counter
c = Counter()
for row in conn.execute("SELECT feed_id, type FROM SnsMessage_tmp3"):
    fid, typ = row
    if fid not in present:
        c[typ] += 1
for k, v in c.most_common():
    print(f"  type={k}: {v} 条")
conn.close()

# ---------- 聊天库: 找她的会话 ----------
print("\n" + "=" * 76)
print("聊天库: 是否有与她的会话")
print("=" * 76)
msg_dir = DEC / 'message'
for mf in sorted(msg_dir.glob('message_*.db')):
    if mf.name.endswith('-wal') or 'fts' in mf.name:
        continue
    try:
        conn = sqlite3.connect(f"file:{mf}?mode=ro", uri=True, timeout=5)
        conn.text_factory = bytes
        tabs = [ds(t[0]) for t in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        msg_tabs = [t for t in tabs if t.startswith('Msg_')]
        found = []
        for t in msg_tabs:
            try:
                n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                if n == 0:
                    continue
                # 取一行看看 talker
                r = conn.execute(f'SELECT * FROM "{t}" LIMIT 1').fetchone()
                cols = [ds(x[1]) for x in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
                d = {c: ds(v) for c, v in zip(cols, r)}
                talker = d.get('talker', '') or ''
                if talker in (A1, A2):
                    found.append((t, n, talker))
            except Exception:
                continue
        print(f"  {mf.name}: {len(msg_tabs)} 个消息表, 与她会话 {len(found)} 个 {found}")
        conn.close()
    except Exception as e:
        print(f"  {mf.name}: 失败 {str(e)[:50]}")
