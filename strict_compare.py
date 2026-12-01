"""严格对比: 解密副本 vs 原始加密DB(含WAL) 的逐月朋友圈数量"""
import sys, sqlite3, re, shutil, json
from pathlib import Path
from datetime import datetime
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')

sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
decrypted_sns = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")

def month_hist(rows):
    c = Counter()
    for (content,) in rows:
        if isinstance(content, bytes):
            content = content.decode('utf-8', errors='replace')
        m = re.search(r"<createTime>(\d+)</createTime>", content)
        if m:
            ts = int(m.group(1))
            if ts > 0:
                dt = datetime.fromtimestamp(ts)
                c[f"{dt.year}-{dt.month:02d}"] += 1
    return c

# --- A. 解密副本 ---
conn = sqlite3.connect(str(decrypted_sns))
conn.text_factory = bytes
dec_rows = conn.execute("SELECT content FROM SnsTimeLine").fetchall()
dec_hist = month_hist(dec_rows)
dec_total = len(dec_rows)
conn.close()

# --- B. 原始加密DB + WAL (通过 sqlcipher3 读取, 自动合并WAL) ---
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_cmp")
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir()
for name in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    src = sns_dir / name
    if src.exists(): shutil.copy2(src, tmp / name)

import sqlcipher3
keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
key_info = [v for k, v in keys.items() if 'sns' in k.lower()][0]
oconn = sqlcipher3.connect(str(tmp / 'sns.db'))
ocur = oconn.cursor()
ocur.execute("PRAGMA cipher_compatibility = 4")
ocur.execute(f"PRAGMA key = \"x'{key_info['enc_key']}'\"")
ocur.execute("PRAGMA cipher_page_size = 4096")
ocur.execute("PRAGMA kdf_iter = 256000")
ocur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
ocur.execute("PRAGMA cipher_fast_kdf_iter = 2")
orig_rows = ocur.execute("SELECT content FROM SnsTimeLine").fetchall()
orig_hist = month_hist(orig_rows)
orig_total = len(orig_rows)
oconn.close()
shutil.rmtree(tmp, ignore_errors=True)

print("=" * 62)
print("逐月朋友圈数量对比")
print("=" * 62)
print(f"{'月份':<10}{'解密副本':>10}{'原始DB+WAL':>12}{'差异':>10}")
all_months = sorted(set(dec_hist) | set(orig_hist), reverse=True)
for ym in all_months[:18]:
    a, b = dec_hist.get(ym, 0), orig_hist.get(ym, 0)
    diff = a - b
    mark = '' if diff == 0 else ('  <-- 副本多' if diff > 0 else '  <-- 原始多!')
    print(f"{ym:<10}{a:>10}{b:>12}{diff:>+10}{mark}")
print(f"{'合计':<10}{dec_total:>10}{orig_total:>12}{dec_total-orig_total:>+10}")
