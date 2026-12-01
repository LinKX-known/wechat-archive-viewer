"""检查另外两个微信账号的 sns.db 是否包含她的朋友圈"""
import sys, shutil, sqlite3, json
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
import sqlcipher3

target = 'wxid_p3v8v0jx3ino21'
root = Path(r"C:\Users\c1135\Documents\xwechat_files")
keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())

def find_key(rel):
    for k, v in keys.items():
        if k.replace('/', '\\').lower().endswith(rel.lower()):
            return v.get('enc_key')
    return None

accounts = [d for d in root.iterdir() if d.is_dir() and d.name.startswith('wxid_')]
print(f"账号目录 {len(accounts)} 个\n")

for acc in accounts:
    sns = acc / "db_storage" / "sns" / "sns.db"
    if not sns.exists():
        print(f"[跳过] {acc.name}: 无 sns.db")
        continue
    size = sns.stat().st_size / 1024 / 1024
    print(f"[检查] {acc.name}  sns.db {size:.2f}MB")

    key = find_key(r"sns\sns.db")
    if not key:
        print("   无密钥")
        continue

    tmp = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_acc")
    if tmp.exists(): shutil.rmtree(tmp)
    tmp.mkdir()
    for n in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
        s = sns.parent / n
        if s.exists(): shutil.copy2(s, tmp / n)

    try:
        conn = sqlcipher3.connect(str(tmp / 'sns.db'))
        cur = conn.cursor()
        cur.execute("PRAGMA cipher_compatibility = 4")
        cur.execute(f"PRAGMA key = \"x'{key}'\"")
        cur.execute("PRAGMA cipher_page_size = 4096")
        cur.execute("PRAGMA kdf_iter = 256000")
        cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
        cur.execute("PRAGMA cipher_fast_kdf_iter = 2")
        total = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
        hers = 0
        for (u,) in cur.execute("SELECT user_name FROM SnsTimeLine").fetchall():
            uu = u.decode('utf-8', 'replace') if isinstance(u, bytes) else u
            if uu == target:
                hers += 1
        print(f"   总 {total} 行, 她的 {hers} 条")
        conn.close()
    except Exception as e:
        print(f"   读取失败: {str(e)[:70]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
