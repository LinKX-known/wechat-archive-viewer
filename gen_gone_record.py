"""生成她已消失动态的完整记录(含残存点赞/评论), 输出 Markdown + CSV"""
import sys, sqlite3, csv
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DEC = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
A1, A2 = 'wxid_p3v8v0jx3ino21', 'wxid_dgcwvqv9jbxe19'
OUT_MD = Path(r"C:\Users\c1135\Desktop\朋友圈照片\已消失动态记录.md")
OUT_CSV = Path(r"C:\Users\c1135\Desktop\朋友圈照片\已消失动态记录.csv")

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8', errors='replace')
        except Exception: return ''
    return v

conn = sqlite3.connect(f"file:{DEC/'sns'/'sns.db'}?mode=ro", uri=True, timeout=8)
conn.text_factory = bytes

present = set(t for (t,) in conn.execute("SELECT tid FROM SnsTimeLine").fetchall())
lo, hi = min(present), max(present)

gone = {}
for tid, uname, ct in conn.execute("SELECT tid, username, create_time FROM SnsTopItem_1"):
    u = ds(uname)
    if u not in (A1, A2):
        continue
    if not (lo <= tid <= hi) or tid in present:
        continue
    gone[tid] = (u, ct)

print(f"她的已消失动态: {len(gone)} 条")

inter = {}
for fid, typ, fn, content, ct in conn.execute(
        "SELECT feed_id, type, from_nickname, content, create_time FROM SnsMessage_tmp3"):
    if fid not in gone:
        continue
    inter.setdefault(fid, []).append((ds(typ), ds(fn), ds(content), ct))

rows = []
md = ["# 张瑜倩 已消失的朋友圈动态记录", ""]
md.append(f"> 生成时间：{datetime.now():%Y-%m-%d %H:%M}")
md.append("> 说明：这些动态曾存在于微信本地数据库，后被清除。文字和图片内容已无法恢复，")
md.append("> 下表是根据微信索引表和互动记录还原出的「曾存在过的动态清单」。")
md.append("")
md.append(f"共 **{len(gone)}** 条。")
md.append("")
md.append("| 序号 | 账号 | 时间 | 残存互动 |")
md.append("|------|------|------|----------|")

for i, (tid, (u, ct)) in enumerate(
        sorted(gone.items(), key=lambda x: x[1][1] or 0, reverse=True), 1):
    t = datetime.fromtimestamp(ct).strftime('%Y-%m-%d %H:%M') if ct else '?'
    acct = '晚夜玉衡(3ino21)' if u == A1 else 'Delayney-(jbxe19)'
    msgs = inter.get(tid, [])
    if msgs:
        parts = []
        for typ, fn, content, mct in msgs:
            kind = '赞' if typ == '1' or typ == 1 else ('评' if typ == '2' or typ == 2 else f'type{typ}')
            c = f'「{content}」' if content else ''
            parts.append(f"{fn}{kind}{c}")
        inter_txt = '；'.join(parts)
    else:
        inter_txt = '—'
    md.append(f"| {i} | {acct} | {t} | {inter_txt} |")
    rows.append({
        '序号': i, '账号': acct, '时间': t, 'tid': tid,
        '残存互动': inter_txt,
    })

md.append("")
md.append("## 能确认的关键一条")
md.append("")
md.append("**2026-05-02 01:51**（五一假期第二天凌晨）——这是她五一期间唯一一条可确认曾存在过的动态：")
md.append("")
md.append("- 05-02 02:41 **拼搏** 点了赞")
md.append("- 05-02 13:58 **曾春雅** 评论：「[苦涩]」")
md.append("")
md.append("正文和照片内容已无法恢复。")
md.append("")

OUT_MD.write_text('\n'.join(md), encoding='utf-8')

with open(OUT_CSV, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=['序号', '账号', '时间', 'tid', '残存互动'])
    w.writeheader()
    for r in rows:
        w.writerow(r)

print(f"已生成:\n  {OUT_MD}\n  {OUT_CSV}")

# 顺便统计: 她的 26 条里有多少有残存互动
with_inter = sum(1 for tid in gone if tid in inter)
print(f"\n其中 {with_inter} 条有残存互动记录")
print(f"其余 {len(gone)-with_inter} 条只剩索引时间, 无任何内容")

conn.close()
