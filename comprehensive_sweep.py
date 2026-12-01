"""全面清点: 本机所有可能含朋友圈数据的来源
1. 所有固定磁盘的全部文件
2. 回收站 $Recycle.Bin
3. 卷影副本 (vssadmin)
4. git 历史里的所有大 blob
5. 微信 Backup 目录里的包
"""
import os, sys, sqlite3, subprocess, json
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

TARGET = 'wxid_p3v8v0jx3ino21'
MARK = b'SnsTimeLine'

def ds(v):
    if isinstance(v, bytes):
        try: return v.decode('utf-8')
        except Exception: return ''
    return v or ''

def probe_sqlite(fp, size):
    """尝试作为 SQLite 打开并检查是否有 SnsTimeLine 表"""
    try:
        conn = sqlite3.connect(f"file:{fp}?mode=ro", uri=True, timeout=2)
        conn.text_factory = bytes
        names = [ds(t[0]) for t in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        if 'SnsTimeLine' not in names:
            conn.close()
            return None
        total = conn.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        hers = sum(1 for (u,) in conn.execute("SELECT user_name FROM SnsTimeLine").fetchall()
                   if ds(u) == TARGET)
        conn.close()
        return (total, hers, size, fp)
    except Exception:
        return None

print("=" * 78)
print("全面清点所有可能的朋友圈数据来源")
print("=" * 78)

results = []

# ---------- 1. 所有固定磁盘 ----------
print("\n[1] 扫描所有固定磁盘...")
drives = []
for letter in 'CDEFGHIJ':
    p = f"{letter}:\\"
    if os.path.exists(p):
        drives.append(p)
print(f"  磁盘: {drives}")

skip_dirs = {'windows', 'winsxs', 'servicing', 'assembly', 'driverstore', 'node_modules',
             '.git', 'site-packages', 'appdata\\local\\microsoft', 'appdata\\local\\packages'}

scanned = 0
for drv in drives:
    for root, dirs, files in os.walk(drv):
        low = root.lower()
        if any(s in low for s in skip_dirs):
            dirs[:] = []
            continue
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if st.st_size < 5_000_000 or st.st_size > 700_000_000:
                continue
            scanned += 1
            r = probe_sqlite(fp, st.st_size)
            if r:
                mt = datetime.fromtimestamp(st.st_mtime).strftime('%m-%d %H:%M:%S')
                results.append((st.st_mtime, r[0], r[1], r[2], fp, mt, 'disk'))
                print(f"  ✔ [{mt}] 总{r[0]} 她{r[1]}  {fp}")

print(f"  扫描 {scanned} 个 >5MB 文件")

# ---------- 2. 回收站 ----------
print("\n[2] 检查回收站...")
for letter in 'CDEFGHIJ':
    rb = Path(f"{letter}:\\$Recycle.Bin")
    if not rb.exists():
        continue
    try:
        for root, dirs, files in os.walk(rb):
            for fn in files:
                fp = os.path.join(root, fn)
                try:
                    st = os.stat(fp)
                except Exception:
                    continue
                if st.st_size < 5_000_000:
                    continue
                r = probe_sqlite(fp, st.st_size)
                if r:
                    mt = datetime.fromtimestamp(st.st_mtime).strftime('%m-%d %H:%M:%S')
                    results.append((st.st_mtime, r[0], r[1], r[2], fp, mt, 'recycle'))
                    print(f"  ✔ [{mt}] 总{r[0]} 她{r[1]}  {fp}")
    except Exception as e:
        print(f"  回收站访问受限: {str(e)[:50]}")
print("  回收站检查完成")

# ---------- 3. 卷影副本 ----------
print("\n[3] 检查卷影副本 (VSS)...")
try:
    r = subprocess.run(['vssadmin', 'list', 'shadows'],
                       capture_output=True, timeout=30)
    out = r.stdout.decode('gbk', errors='replace')
    if '没有' in out or 'No items' in out or len(out.strip()) < 50:
        print("  无卷影副本")
    else:
        print(out[:1500])
except Exception as e:
    print(f"  无法查询 (需要管理员): {str(e)[:60]}")

# ---------- 4. git 历史大 blob ----------
print("\n[4] 检查 git 历史中的大文件 (可能含 db)...")
for repo in [r'C:\Users\c1135\Desktop\WECHAT',
             r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool']:
    if not os.path.isdir(os.path.join(repo, '.git')):
        continue
    print(f"  仓库: {repo}")
    try:
        r = subprocess.run(['git', 'rev-list', '--objects', '--all'],
                           capture_output=True, cwd=repo, timeout=120)
        lines = r.stdout.decode('utf-8', errors='replace').strip().split('\n')
        big = []
        for line in lines:
            parts = line.split(' ', 1)
            if len(parts) != 2:
                continue
            sha, path = parts
            if path.endswith('.db') or path.endswith('.db-wal'):
                big.append((sha, path))
        print(f"    git 中 .db 路径: {len(big)} 个")
        for sha, path in big[:20]:
            print(f"      {sha[:8]} {path}")
    except Exception as e:
        print(f"    失败: {str(e)[:60]}")

# ---------- 5. 微信 Backup 目录 ----------
print("\n[5] 微信 Backup 目录(疑似聊天备份, 检查是否为明文SQLite)...")
bk = Path(r'C:\Users\c1135\Documents\xwechat_files\Backup')
if bk.exists():
    n_checked = 0
    n_hit = 0
    for root, dirs, files in os.walk(bk):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
            except Exception:
                continue
            if st.st_size < 5_000_000:
                continue
            n_checked += 1
            with open(fp, 'rb') as f:
                head = f.read(16)
            if head.startswith(b'SQLite format 3'):
                r = probe_sqlite(fp, st.st_size)
                if r:
                    n_hit += 1
                    mt = datetime.fromtimestamp(st.st_mtime).strftime('%m-%d %H:%M:%S')
                    results.append((st.st_mtime, r[0], r[1], r[2], fp, mt, 'backup'))
                    print(f"  ✔ [{mt}] 总{r[0]} 她{r[1]}  {fp}")
    print(f"  检查 {n_checked} 个 >5MB 文件, 明文SQLite命中 {n_hit}")

# ---------- 汇总 ----------
print("\n" + "=" * 78)
print(f"汇总: 找到 {len(results)} 个朋友圈明文库")
print("=" * 78)
results.sort(key=lambda x: x[0])
print(f"{'时间':<20}{'总行':>8}{'她的':>7}{'MB':>9}  来源  路径")
print("-" * 78)
for mt, total, hers, sz, fp, mts, src in results:
    print(f"{mts:<20}{total:>8}{hers:>7}{sz/1024/1024:>9.1f}  {src:<8}{fp}")

if results:
    best = max(results, key=lambda x: (x[1], x[0]))
    print(f"\n数据最多的一份: 总{best[1]} 她{best[2]} -> {best[4]}")
    # 保存清单
    out = Path(r'C:\Users\c1135\Desktop\WECHAT\found_dbs.json')
    out.write_text(json.dumps([
        {"mtime": r[0], "total": r[1], "hers": r[2], "size": r[3], "path": r[4], "source": r[6]}
        for r in results], ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"清单已保存: {out}")
