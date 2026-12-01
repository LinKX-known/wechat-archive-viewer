"""对比: 她自己的动态 vs 她给别人的互动, 按月看缺口"""
import sys, sqlite3, re
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

dec = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
target = 'wxid_p3v8v0jx3ino21'

conn = sqlite3.connect(str(dec))
conn.text_factory = bytes

rows = conn.execute("SELECT tid, content FROM SnsTimeLine").fetchall()

own = Counter()        # 她自己的动态
her_comments = Counter()   # 她评论别人的
her_at = Counter()     # 她被@/被提到的

for tid, content in rows:
    c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else (content or '')
    m = re.search(r'<createTime>(\d{10})</createTime>', c)
    if not m:
        continue
    ts = int(m.group(1))
    ym = datetime.fromtimestamp(ts).strftime('%Y-%m')
    au = re.search(r'<username>([^<]+)</username>', c)
    if au and au.group(1).strip() == target:
        own[ym] += 1
        continue
    # 别人的帖子, 但内容里有她 -> 她评论过 / 被提到
    if target in c:
        her_comments[ym] += 1

# SnsMessage_tmp3 里她主动点赞/评论
msg = conn.execute("""
    SELECT create_time, type FROM SnsMessage_tmp3 WHERE from_username=?
""", (target.encode(),)).fetchall()
msg_cnt = Counter()
for (ct, typ) in msg:
    if ct:
        ym = datetime.fromtimestamp(ct).strftime('%Y-%m')
        msg_cnt[ym] += 1

conn.close()

months = sorted(set(own) | set(her_comments) | set(msg_cnt), reverse=True)
print(f"{'月份':<9}{'自己的动态':>10}{'别人帖含她':>12}{'点赞评论':>10}   判断")
print("-" * 62)
for ym in months:
    a, b, c = own.get(ym, 0), her_comments.get(ym, 0), msg_cnt.get(ym, 0)
    flag = ''
    if a == 0 and (b > 0 or c > 0):
        flag = '  <<< 有活跃但无自己动态, 可能缺失'
    print(f"{ym:<9}{a:>10}{b:>12}{c:>10}{flag}")

print("-" * 62)
print(f"{'合计':<9}{sum(own.values()):>10}{sum(her_comments.values()):>12}{sum(msg_cnt.values()):>10}")

print(f"\n=== 她的 48 条动态完整日期列表 ===")
conn = sqlite3.connect(str(dec))
conn.text_factory = bytes
rows = conn.execute("SELECT content FROM SnsTimeLine").fetchall()
conn.close()
dates = []
for (content,) in rows:
    c = content.decode('utf-8', errors='replace') if isinstance(content, bytes) else (content or '')
    au = re.search(r'<username>([^<]+)</username>', c)
    if not (au and au.group(1).strip() == target):
        continue
    m = re.search(r'<createTime>(\d{10})</createTime>', c)
    if m:
        dm = re.search(r'<contentDesc>(?:<!\[CDATA\[)?([\s\S]{0,30})', c[m.end():])
        desc = dm.group(1).split('<')[0][:25] if dm else ''
        dates.append((int(m.group(1)), desc))
dates.sort(reverse=True)
for i, (ts, desc) in enumerate(dates, 1):
    print(f"  {i:2d}. {datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M')}  {desc}")
