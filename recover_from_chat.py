"""1) 查她和用户在五一期间(4/28~5/10)的聊天记录
   2) 查 SnsMessage_tmp3 是否还留着指向已消失帖子的评论/点赞
"""
import sys, sqlite3, os, re
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DEC = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
A1 = 'wxid_p3v8v0jx3ino21'
A2 = 'wxid_dgcwvqv9jbxe19'
ME = 'wxid_61tq2ot2i6q622'

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8', errors='replace')
        except Exception: return f"<bin {len(v)}b>"
    return v

lo = int(datetime(2026, 4, 28).timestamp())
hi = int(datetime(2026, 5, 10).timestamp())

print("=" * 76)
print("① 五一期间与她的聊天记录 (4/28 ~ 5/10)")
print("=" * 76)

msg_dir = DEC / 'message'
msg_files = sorted([f for f in msg_dir.glob('message_*.db') if not f.name.endswith('-wal')])
print(f"消息库: {[f.name for f in msg_files]}")

total_found = 0
for mf in msg_files:
    try:
        conn = sqlite3.connect(f"file:{mf}?mode=ro", uri=True, timeout=5)
        conn.text_factory = bytes
        tables = [ds(t[0]) for t in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        msg_tables = [t for t in tables if t.startswith('Msg_') or 'Msg' in t]
        for t in msg_tables:
            try:
                cols = [ds(c[1]) for c in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
                # 找出该表属于哪个用户(通过 Name2Id 或表名)
                rows = conn.execute(
                    f'SELECT * FROM "{t}" WHERE create_time >= ? AND create_time < ? ORDER BY create_time',
                    (lo, hi)).fetchall()
                if not rows:
                    continue
                # 判断是否与她相关
                hit = False
                for r in rows[:5]:
                    blob = ' '.join(ds(v) for v in r)
                    if A1 in blob or A2 in blob:
                        hit = True
                        break
                if hit or t in (f'Msg_{A1}', f'Msg_{A2}'):
                    print(f"\n[{mf.name}] 表 {t}: {len(rows)} 条 (4/28~5/10)")
                    colnames = cols
                    for r in rows[:40]:
                        vals = {c: ds(v) for c, v in zip(colnames, r)}
                        ts = vals.get('create_time', 0)
                        tstr = datetime.fromtimestamp(ts).strftime('%m-%d %H:%M') if ts else '?'
                        typ = vals.get('local_type', vals.get('type', '?'))
                        txt = vals.get('message_content', vals.get('content', vals.get('msg', '')))
                        talker = vals.get('talker', '')
                        print(f"   {tstr} type={typ} talker={str(talker)[:26]}  {str(txt)[:80]}")
                        total_found += 1
            except Exception:
                continue
        conn.close()
    except Exception as e:
        print(f"[{mf.name}] 打开失败: {str(e)[:60]}")

print(f"\n共列出 {total_found} 条相关消息")

# 如果没通过表名匹配, 再全库扫描她的 wxid 在会话里的消息
print("\n" + "=" * 76)
print("② SnsMessage_tmp3 中指向已消失帖子的评论/点赞")
print("=" * 76)

sns_db = DEC / 'sns' / 'sns.db'
conn = sqlite3.connect(f"file:{sns_db}?mode=ro", uri=True, timeout=5)
conn.text_factory = bytes

present = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
print(f"SnsTimeLine 现有 {len(present)} 条")

# 找出所有 feed_id 不在 SnsTimeLine 的消息
orphan = {}
for row in conn.execute("""
    SELECT feed_id, type, from_username, from_nickname, content, create_time
    FROM SnsMessage_tmp3
"""):
    fid, typ, fu, fn, content, ct = row
    if fid in present:
        continue
    orphan.setdefault(fid, []).append((typ, ds(fu), ds(fn), ds(content), ct))

print(f"指向已消失帖子的 feed_id: {len(orphan)} 个, 相关消息 {sum(len(v) for v in orphan.values())} 条")

# 其中与两个张瑜倩相关的
her_related = {}
for fid, msgs in orphan.items():
    for typ, fu, fn, content, ct in msgs:
        if fu in (A1, A2):
            her_related.setdefault(fid, []).append((typ, fn, content, ct))

print(f"其中发件人是她(她给别人点赞/评论)的: {len(her_related)} 个帖子")
for fid, msgs in list(her_related.items())[:20]:
    print(f"  feed={fid}")
    for typ, fn, content, ct in msgs:
        kind = '点赞' if typ == 1 else ('评论' if typ == 2 else f'type{typ}')
        t = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M') if ct else '?'
        print(f"     {t} {kind} {fn}: {content[:60]}")

conn.close()
