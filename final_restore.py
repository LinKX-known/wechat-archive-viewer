"""最终恢复方案: 从微信原始库(含WAL)用sqlcipher3权威读取, 合并所有历史副本, 写入decrypted目录"""
import sys, os, sqlite3, json, shutil, gzip
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3

TARGET = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
out_db = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")
keys_file = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
snap_dir = Path(r"C:\Users\c1135\Desktop\WECHAT\backend\snapshots")

print("=" * 70)
print("最终恢复: 从微信原始库 + 所有副本 + 所有快照 合并最大数据集")
print("=" * 70)

# ============================================================
# 第1步: 用 sqlcipher3 打开微信原始加密库(自动合并WAL)
# ============================================================
print("\n[1/5] 打开微信原始加密库 (sqlcipher3, 含WAL)...")

keys = json.loads(keys_file.read_text())
enc = [v for k, v in keys.items() if 'sns' in k.lower()][0]['enc_key']

tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_final_restore")
if tmp.exists():
    shutil.rmtree(tmp)
tmp.mkdir()

# 复制主文件 + WAL + SHM
for n in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
    s = sns_dir / n
    if s.exists():
        shutil.copy2(s, tmp / n)
        print(f"  复制 {n} ({s.stat().st_size/1024/1024:.1f}MB)")

src = sqlcipher3.connect(str(tmp / 'sns.db'))
cur = src.cursor()
cur.execute("PRAGMA cipher_compatibility = 4")
cur.execute(f"PRAGMA key = \"x'{enc}'\"")
cur.execute("PRAGMA cipher_page_size = 4096")
cur.execute("PRAGMA kdf_iter = 256000")
cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
cur.execute("PRAGMA cipher_fast_kdf_iter = 2")

# 验证可读
total_live = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
hers_live = sum(1 for (u,) in cur.execute("SELECT user_name FROM SnsTimeLine") if (u.decode('utf-8','replace') if isinstance(u,bytes) else u) == TARGET)
print(f"  微信原始库: {total_live} 行, 她 {hers_live} 条")

# ============================================================
# 第2步: 导出到明文库
# ============================================================
print("\n[2/5] 导出到明文库...")

export_db = tmp / 'export.db'
dst = sqlite3.connect(str(export_db))

tables = [t[0] for t in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]

for t in tables:
    row = cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    if not row or not row[0]:
        continue
    ddl = row[0]
    if isinstance(ddl, bytes):
        ddl = ddl.decode('utf-8', 'replace')
    dst.execute(ddl)
    # 获取列名，跳过二进制列（会导致 UTF-8 解码失败）
    col_info = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
    col_names = [c[1] for c in col_info]
    binary_cols = {'pack_info_buf', 'remind_self_info'}
    safe_cols = [c for c in col_names if c not in binary_cols]
    select_expr = ", ".join(f'"{c}"' if c in safe_cols else 'NULL' for c in col_names)
    try:
        rows = cur.execute(f'SELECT {select_expr} FROM "{t}"').fetchall()
    except Exception as e2:
        print(f"  {t}: 跳过 ({str(e2)[:60]})")
        continue
    if rows:
        ph = ",".join(["?"] * len(rows[0]))
        dst.executemany(f'INSERT INTO "{t}" VALUES ({ph})', rows)
    print(f"  {t}: {len(rows)} 行")

dst.commit()
src.close()

# ============================================================
# 第3步: 从所有历史副本中补充额外的行
# ============================================================
print("\n[3/5] 从历史副本补充...")

existing_tids = set(r[0] for r in dst.execute("SELECT tid FROM SnsTimeLine").fetchall())
added_from_copies = 0

# 已知副本
copies = [
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db",
    r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db.old",
    r"C:\Users\c1135\Desktop\WECHAT\_backup_20261201_175352\decrypted_sns.db",
    r"C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5\sns__sns.db",
]

for cp in copies:
    if not os.path.exists(cp):
        continue
    try:
        c = sqlite3.connect(cp, timeout=5)
        c.text_factory = bytes
        n = 0
        for tid, uname, content in c.execute("SELECT tid, user_name, content FROM SnsTimeLine"):
            if tid in existing_tids:
                continue
            u = uname.decode('utf-8','replace') if isinstance(uname, bytes) else uname
            co = content.decode('utf-8','replace') if isinstance(content, bytes) else content
            dst.execute("INSERT INTO SnsTimeLine (tid, user_name, content) VALUES (?,?,?)", (tid, u, co))
            existing_tids.add(tid)
            n += 1
        c.close()
        if n > 0:
            print(f"  {os.path.basename(cp)}: +{n} 行")
            added_from_copies += n
    except Exception as e:
        print(f"  {os.path.basename(cp)}: 失败 ({e})")

# ============================================================
# 第4步: 从所有快照中补充
# ============================================================
print("\n[4/5] 从快照补充...")

added_from_snaps = 0
if snap_dir.exists():
    for f in sorted(snap_dir.glob("sns_rows_*.jsonl.gz")):
        n = 0
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as fh:
                for line in fh:
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    tid = o.get("tid")
                    if tid is None or tid in existing_tids:
                        continue
                    dst.execute(
                        "INSERT INTO SnsTimeLine (tid, user_name, content) VALUES (?,?,?)",
                        (tid, o.get("u", ""), o.get("c", "")))
                    existing_tids.add(tid)
                    n += 1
        except Exception as e:
            print(f"  {f.name}: 失败 ({e})")
        if n > 0:
            print(f"  {f.name}: +{n} 行")
            added_from_snaps += n

dst.commit()

# ============================================================
# 第5步: 校验并写入
# ============================================================
print("\n[5/5] 校验...")

final_total = dst.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
final_hers = dst.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (TARGET,)).fetchone()[0]
ty = dst.execute("SELECT typeof(user_name) FROM SnsTimeLine LIMIT 1").fetchone()[0]
dst.close()

print(f"  最终: {final_total} 行, 她 {final_hers} 条, user_name类型={ty}")
print(f"  从副本补充: +{added_from_copies}")
print(f"  从快照补充: +{added_from_snaps}")
print(f"  微信原始库: {total_live}")
print(f"  净增: {final_total - total_live}")

if final_total >= total_live and ty == 'text':
    # 备份当前
    if out_db.exists():
        bak = out_db.with_suffix('.db.pre_restore')
        shutil.copy2(out_db, bak)
        print(f"\n  已备份当前库到 {bak.name}")
    
    shutil.copy2(export_db, out_db)
    print(f"  ✅ 已写入 {out_db}")
    print(f"  ✅ 总行数: {total_live} → {final_total} (+{final_total - total_live})")
    print(f"  ✅ 她的条数: {hers_live} → {final_hers} (+{final_hers - hers_live})")
else:
    print("  ❌ 校验未通过, 未覆盖")

# 清理
shutil.rmtree(tmp, ignore_errors=True)

print("\n" + "=" * 70)
print("完成")
print("=" * 70)
