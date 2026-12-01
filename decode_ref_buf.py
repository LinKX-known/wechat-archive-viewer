"""解码 SnsMessage_tmp3 的 serialized_comment_buf / serialized_ref_buf
   看是否残留被引用帖子的内容
"""
import sys, sqlite3, re
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DEC = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
sns = DEC / 'sns' / 'sns.db'
MAY_TID = -3534668895709482377   # 她的 2026-05-02 01:51 五一动态

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8', errors='replace')
        except Exception: return ''
    return v

def printable(b: bytes) -> str:
    """提取二进制里的可打印字符串"""
    if not b:
        return ''
    out = []
    cur = []
    for ch in b:
        if 32 <= ch < 127 or ch >= 0x80:
            cur.append(ch)
        else:
            if len(cur) >= 3:
                out.append(bytes(cur).decode('utf-8', errors='ignore'))
            cur = []
    if len(cur) >= 3:
        out.append(bytes(cur).decode('utf-8', errors='ignore'))
    return ' | '.join(s for s in out if s.strip())

conn = sqlite3.connect(f"file:{sns}?mode=ro", uri=True, timeout=8)
conn.text_factory = bytes

print("=" * 78)
print("解码她 2026-05-02 那条动态的遗留互动消息")
print("=" * 78)

rows = conn.execute("""
    SELECT local_id, create_time, type, from_username, from_nickname, content,
           serialized_comment_buf, serialized_ref_buf, client_id
    FROM SnsMessage_tmp3 WHERE feed_id=?
""", (MAY_TID,)).fetchall()

print(f"记录数: {len(rows)}")
for r in rows:
    lid, ct, typ, fu, fn, content, cb, rb, cid = r
    t = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M:%S') if ct else '?'
    print(f"\n--- local_id={lid}  {t}  type={typ} ---")
    print(f"  发件人: {ds(fn)} ({ds(fu)})")
    print(f"  content: {ds(content)}")
    print(f"  client_id: {ds(cid)}")
    print(f"  comment_buf ({len(cb) if cb else 0} bytes):")
    print(f"    hex : {cb.hex()[:300] if cb else ''}")
    print(f"    str : {printable(cb)[:300] if cb else ''}")
    print(f"  ref_buf ({len(rb) if rb else 0} bytes):")
    print(f"    hex : {rb.hex()[:300] if rb else ''}")
    print(f"    str : {printable(rb)[:300] if rb else ''}")

# 对该 tid 在 SnsTopItem_1 里的记录
print("\n" + "=" * 78)
print("SnsTopItem_1 中该动态的记录")
print("=" * 78)
for r in conn.execute("SELECT tid, username, summary, create_time, last_read_time, is_read FROM SnsTopItem_1 WHERE tid=?",
                      (MAY_TID,)):
    print(f"  tid={r[0]} user={ds(r[1])} summary={ds(r[2])!r} ct={r[3]} read={r[4]} is_read={r[5]}")

# 全局: 所有 orphan feed_id 的互动中的 ref_buf 是否含帖子正文
print("\n" + "=" * 78)
print("检查所有已消失帖子的互动消息, ref_buf 是否含正文")
print("=" * 78)
present = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
checked = 0
for r in conn.execute("SELECT feed_id, from_nickname, content, serialized_ref_buf FROM SnsMessage_tmp3"):
    fid, fn, content, rb = r
    if fid in present or not rb:
        continue
    checked += 1
    s = printable(rb)
    if s and len(s) > 8:
        print(f"  feed={fid}  from={ds(fn)}  ref_buf 可读: {s[:160]}")
print(f"\n检查了 {checked} 条 orphan 互动")

conn.close()
