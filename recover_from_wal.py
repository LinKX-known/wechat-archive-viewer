"""从 WAL 的旧世代帧中恢复被删除的朋友圈页面"""
import sys, re, json
from pathlib import Path
from collections import Counter
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')

PAGE_SZ = 4096
RESERVE = 80
IV_SZ = 16
FRAME_HDR = 24
SQLITE_HDR = b"SQLite format 3\x00"

sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
main_db = sns_dir / "sns.db"
wal = sns_dir / "sns.db-wal"

keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
key_info = [v for k, v in keys.items() if 'sns' in k.lower()][0]
enc_key = bytes.fromhex(key_info['enc_key'])

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

def decrypt_page(page: bytes, pgno: int) -> bytes:
    iv = page[PAGE_SZ-RESERVE: PAGE_SZ-RESERVE+IV_SZ]
    start = 16 if pgno == 1 else 0
    enc = page[start: PAGE_SZ-RESERVE]
    if len(enc) % 16:
        enc = enc[:len(enc)//16*16]
    try:
        d = Cipher(algorithms.AES(enc_key), modes.CBC(iv)).decryptor()
        plain = d.update(enc) + d.finalize()
        if pgno == 1:
            return SQLITE_HDR + plain
        return plain
    except Exception:
        return b''

wal_data = wal.read_bytes()
one = FRAME_HDR + PAGE_SZ
nframes = (len(wal_data) - 32) // one
print(f"WAL: {len(wal_data)} bytes, {nframes} frames")

target = 'wxid_p3v8v0jx3ino21'
good_pages = 0
recovered_ts = Counter()      # createTime -> 出现次数
recovered_desc = {}           # createTime -> 文本
author_hits = 0

for i in range(nframes):
    off = 32 + i * one
    if off + one > len(wal_data):
        break
    pgno = int.from_bytes(wal_data[off:off+4], 'big')
    if pgno == 0:
        continue
    page = wal_data[off+FRAME_HDR: off+FRAME_HDR+PAGE_SZ]
    plain = decrypt_page(page, pgno)
    if not plain:
        continue
    # 校验是否像合法 btree 页
    ptype = plain[0]
    if ptype not in (2, 5, 7, 10, 13):
        continue
    good_pages += 1

    txt = plain.decode('utf-8', errors='replace')
    # 该页是否包含"她是作者"的动态
    for m in re.finditer(r'<username>' + re.escape(target) + r'</username>', txt):
        author_hits += 1
    # 提取所有 createTime（该页可能含多条帖子）
    for m in re.finditer(r'<createTime>(\d{10})</createTime>', txt):
        ts = int(m.group(1))
        recovered_ts[ts] += 1
        if ts not in recovered_desc:
            after = txt[m.end():m.end()+800]
            dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,60})', after)
            if dm:
                recovered_desc[ts] = dm.group(1).split('<')[0][:50]

print(f"合法解密页: {good_pages}/{nframes}")
print(f"含'她是作者'标记的页片段: {author_hits}")
print(f"从 WAL 提取到的不同 createTime: {len(recovered_ts)}")

# 对比数据库里她已有的 48 条
import sqlite3
conn = sqlite3.connect(str(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")))
conn.text_factory = bytes
rows = conn.execute("SELECT content FROM SnsTimeLine").fetchall()
conn.close()
db_ts = set()
for (c,) in rows:
    s = c.decode('utf-8', errors='replace') if isinstance(c, bytes) else (c or '')
    m = re.search(r'<createTime>(\d{10})</createTime>', s)
    if m:
        db_ts.add(int(m.group(1)))

missing = [t for t in recovered_ts if t not in db_ts]
print(f"\nWAL 中存在但数据库中缺失的时间点: {len(missing)}")
for t in sorted(missing, reverse=True)[:25]:
    d = datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M')
    print(f"  {d}  x{recovered_ts[t]}  {recovered_desc.get(t,'')[:40]}")
