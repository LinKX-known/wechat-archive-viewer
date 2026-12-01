"""从 90MB 原始文件字节中暴力提取所有朋友圈帖子的 XML 内容
   不依赖 SnsTimeLine 表, 直接在文件字节里找 <SnsDataItem> 块
"""
import sys, re, sqlite3, os
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'

# 候选源文件
sources = [
    ("当前恢复库", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"),
    ("17:30副本",  r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db"),
    ("17:48备份",  r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db"),
    ("当前明文库", r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db"),
]

def get_db_tids(path):
    conn = sqlite3.connect(path)
    conn.text_factory = bytes
    tids = set()
    for (t,) in conn.execute("SELECT tid FROM SnsTimeLine"):
        tids.add(t)
    conn.close()
    return tids

print("=" * 80)
print("原始字节级恢复: 在 90MB 文件中暴力提取所有帖子 XML")
print("=" * 80)

all_recovered = {}   # createTime -> {text, user, tid}
summary = []

for label, path in sources:
    if not os.path.exists(path):
        continue
    size = os.path.getsize(path)
    print(f"\n[{label}] {size/1024/1024:.1f}MB")

    db_tids = get_db_tids(path)
    print(f"  表内 tid: {len(db_tids)}")

    with open(path, 'rb') as f:
        data = f.read()

    # 找所有 <createTime>NNNNNNNNNN</createTime>
    times = re.findall(rb'<createTime>(\d{9,11})</createTime>', data)
    uniq_times = set(int(t) for t in times)
    print(f"  原始字节中 createTime 出现 {len(times)} 次, 唯一 {len(uniq_times)} 个")

    # 与表内对比: 表里的 createTime 集合
    conn = sqlite3.connect(path)
    conn.text_factory = bytes
    tbl_times = set()
    for (c,) in conn.execute("SELECT content FROM SnsTimeLine"):
        s = c.decode('utf-8', 'replace') if isinstance(c, bytes) else (c or '')
        for m in re.finditer(r'<createTime>(\d{9,11})</createTime>', s):
            tbl_times.add(int(m.group(1)))
    conn.close()
    print(f"  表内 createTime: {len(tbl_times)}")

    orphan_times = uniq_times - tbl_times
    print(f"  ★ 字节中有但表里没有的 createTime: {len(orphan_times)}")
    if orphan_times:
        for t in sorted(orphan_times, reverse=True)[:30]:
            print(f"      {datetime.fromtimestamp(t):%Y-%m-%d %H:%M}  (ts={t})")

    # 对每个 orphan 时间, 提取上下文
    for t in orphan_times:
        needle = f"<createTime>{t}</createTime>".encode()
        idx = data.find(needle)
        if idx < 0:
            continue
        ctx = data[max(0, idx-8000): idx+8000]
        ctext = ctx.decode('utf-8', errors='replace')
        # 找 contentDesc
        m_desc = re.search(r'<contentDesc><!\[CDATA\[(.*?)\]\]></contentDesc>', ctext, re.S)
        if not m_desc:
            m_desc = re.search(r'<contentDesc>(.*?)</contentDesc>', ctext, re.S)
        # 找 username
        m_user = re.search(r'<username>([^<]+)</username>', ctext)
        # 找 tid
        m_tid = re.search(r'<tid>(-?\d+)</tid>', ctext)
        # 判断是否有媒体
        has_media = '<mediaList>' in ctext or '<media>' in ctext

        rec = {
            'time': t,
            'zh': datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M'),
            'user': m_user.group(1) if m_user else '',
            'tid': int(m_tid.group(1)) if m_tid else None,
            'text': (m_desc.group(1).strip()[:120] if m_desc else ''),
            'media': has_media,
        }
        key = t
        if key not in all_recovered:
            all_recovered[key] = rec
            her = ' 【她的】' if rec['user'] == TARGET else ''
            print(f"      → {rec['zh']}  user={rec['user'][:24]}{her}  媒体={rec['media']}  {rec['text'][:50]}")

    # 统计: 她 wxid 在原始字节中出现次数
    her_count = data.count(TARGET.encode())
    print(f"  她的 wxid 在原始字节中出现: {her_count} 次")

print("\n" + "=" * 80)
print(f"字节级恢复汇总: 找到 {len(all_recovered)} 个表里没有的帖子")
print("=" * 80)
if all_recovered:
    hers = [r for r in all_recovered.values() if r['user'] == TARGET]
    print(f"其中她的: {len(hers)} 条")
    for r in sorted(hers, key=lambda x: x['time'], reverse=True):
        print(f"  {r['zh']}  {r['text'][:60]}")
    # 保存
    import json
    out = Path(r"C:\Users\c1135\Desktop\WECHAT\recovered_orphans.json")
    out.write_text(json.dumps(list(all_recovered.values()), ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"\n已保存: {out}")
else:
    print("未找到任何表外帖子内容 —— 文件内确实没有残留")
