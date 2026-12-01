"""关键实验: 删除陈旧 -shm, 让 SQLite 从 WAL 重建索引, 看行数是否变多"""
import sys, shutil, sqlite3, json, os
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3

wxid = 'wxid_p3v8v0jx3ino21'
sns_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")

keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
enc = [v for k, v in keys.items() if 'sns' in k.lower()][0]['enc_key']


def try_read(label, include_shm):
    tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_waltest")
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    shutil.copy2(sns_dir / 'sns.db', tmp / 'sns.db')
    if (sns_dir / 'sns.db-wal').exists():
        shutil.copy2(sns_dir / 'sns.db-wal', tmp / 'sns.db-wal')
    if include_shm and (sns_dir / 'sns.db-shm').exists():
        shutil.copy2(sns_dir / 'sns.db-shm', tmp / 'sns.db-shm')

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
            uu = u.decode('utf-8', 'replace') if isinstance(u, bytes) else u
            if uu == wxid:
                hers += 1
        # 尝试 checkpoint
        ck = None
        try:
            ck = cur.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
        except Exception as e:
            ck = f"err:{e}"
        conn.close()
        print(f"[{label}] 总 {total} 行, 她的 {hers} 条, checkpoint={ck}")
        return total, hers
    except Exception as e:
        print(f"[{label}] 失败: {str(e)[:100]}")
        return None, None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


print(f"源文件:")
for f in sorted(sns_dir.iterdir()):
    st = f.stat()
    print(f"  {f.name:<14} {st.st_size/1024/1024:7.1f}MB  {datetime.fromtimestamp(st.st_mtime):%m-%d %H:%M:%S}")

print()
a = try_read("带旧shm(现状)", True)
b = try_read("不带shm(重建索引)", False)

print()
if a[0] and b[0]:
    if b[0] > a[0]:
        print(f"*** WAL 里有额外 {b[0]-a[0]} 行, 她多 {b[1]-a[1]} 条! 陈旧 shm 掩盖了数据 ***")
    else:
        print("两种方式行数一致 -> WAL 中没有额外数据, 现状即为微信库真实内容")
