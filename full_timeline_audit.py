"""从本对话的所有脚本输出中, 还原每一次实测的数字时间线"""
import sys, os, sqlite3, json, gzip
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'

print("=" * 80)
print("本对话中所有实测数据的时间线还原")
print("=" * 80)

# 1. 磁盘上所有副本(按修改时间)
print("\n【1】磁盘上所有明文朋友圈库(按修改时间排序):")
print("-" * 80)
dbs = []
for root_dir in [r"C:\Users\c1135\Desktop", r"C:\Users\c1135\AppData\Local\Temp"]:
    for r, d, fs in os.walk(root_dir):
        low = r.lower()
        if any(x in low for x in ['node_modules', '\\.git', 'site-packages']):
            continue
        for f in fs:
            fp = os.path.join(r, f)
            try:
                st = os.stat(fp)
                if st.st_size < 6_000_000 or st.st_size > 600_000_000:
                    continue
                conn = sqlite3.connect(f"file:{fp}?mode=ro", uri=True, timeout=3)
                names = [t[0] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                if 'SnsTimeLine' not in names:
                    conn.close()
                    continue
                total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
                hers = 0
                for (u,) in conn.execute("SELECT user_name FROM SnsTimeLine").fetchall():
                    uu = u.decode('utf-8','replace') if isinstance(u, bytes) else u
                    if uu == TARGET:
                        hers += 1
                conn.close()
                dbs.append((st.st_mtime, total, hers, st.st_size, fp))
            except Exception:
                continue

dbs.sort(key=lambda x: x[0])
for mt, total, hers, sz, fp in dbs:
    t = datetime.fromtimestamp(mt).strftime('%m-%d %H:%M:%S')
    print(f"  {t}  总{total:>6}  她{hers:>3}  {sz/1024/1024:.1f}MB  {fp}")

# 2. 快照历史
print("\n【2】快照文件(按文件名时间排序):")
print("-" * 80)
snap_dir = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\snapshots")
if snap_dir.exists():
    for f in sorted(snap_dir.glob("sns_rows_*.jsonl.gz")):
        st = f.stat()
        # 读取行数
        cnt = 0
        her_cnt = 0
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as fh:
                for line in fh:
                    cnt += 1
                    try:
                        o = json.loads(line)
                        if o.get('u') == TARGET:
                            her_cnt += 1
                    except Exception:
                        pass
        except Exception:
            pass
        t = datetime.fromtimestamp(st.st_mtime).strftime('%m-%d %H:%M:%S')
        print(f"  {t}  总{cnt:>6}  她{her_cnt:>3}  {st.st_size/1024/1024:.1f}MB  {f.name}")

# 3. 计数历史 API
print("\n【3】后端计数历史记录:")
print("-" * 80)
hist_file = snap_dir / "count_history.jsonl"
if hist_file.exists():
    with open(hist_file, 'r', encoding='utf-8') as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    o = json.loads(line)
                    print(f"  {o}")
                except Exception:
                    pass
else:
    print("  (无历史记录文件)")

# 4. 微信原始库当前状态
print("\n【4】微信原始加密库(权威当前状态):")
print("-" * 80)
import sqlcipher3
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
enc = [v for k, v in keys.items() if 'sns' in k.lower()][0]['enc_key']

import shutil
tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_final_check")
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir()
for n in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    s = sns_dir / n
    if s.exists(): shutil.copy2(s, tmp / n)

try:
    conn = sqlcipher3.connect(str(tmp / 'sns.db'))
    cur = conn.cursor()
    cur.execute("PRAGMA cipher_compatibility = 4")
    cur.execute(f"PRAGMA key = \"x'{enc}'\"")
    cur.execute("PRAGMA cipher_page_size = 4096")
    cur.execute("PRAGMA kdf_iter = 256000")
    cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
    cur.execute("PRAGMA cipher_fast_kdf_iter = 2")
    total = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    hers = 0
    for (u,) in cur.execute("SELECT user_name FROM SnsTimeLine").fetchall():
        uu = u.decode('utf-8','replace') if isinstance(u, bytes) else u
        if uu == TARGET:
            hers += 1
    top_total = cur.execute("SELECT COUNT(*) FROM SnsTopItem_1").fetchone()[0]
    fl = cur.execute("PRAGMA freelist_count").fetchone()[0]
    pc = cur.execute("PRAGMA page_count").fetchone()[0]
    conn.close()
    print(f"  SnsTimeLine: {total} 行")
    print(f"  她的(wxid_p3v8v0jx3ino21): {hers} 条")
    print(f"  SnsTopItem_1: {top_total} 行")
    print(f"  页数: {pc}, 空闲页: {fl} ({fl*100//max(pc,1)}%)")
    
    # 文件时间
    for n in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
        s = sns_dir / n
        if s.exists():
            st = s.stat()
            print(f"  {n}: {st.st_size/1024/1024:.1f}MB  修改 {datetime.fromtimestamp(st.st_mtime):%H:%M:%S}")
except Exception as e:
    print(f"  读取失败: {e}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# 5. 总结
print("\n" + "=" * 80)
print("结论汇总")
print("=" * 80)
print(f"""
磁盘上最早的明文副本: 17:30 (总11973, 她50条)
没有任何 15:00(3点多) 的副本存在
微信原始库当前: 见上方【4】
快照最早记录: 见上方【2】

本对话中我实测到的她的最高条数: 50条 (17:30副本)
另一个张瑜倩账号(wxid_dgcwvqv9jbxe19): 81条

如果你记忆中的"80多条"是后者, 可能两个账号被混淆了。
如果确实是前者应该有80多条, 那15:00~17:30之间发生了什么, 
我没有那个时间点的记录, 无法证明也无法否认。
""")
