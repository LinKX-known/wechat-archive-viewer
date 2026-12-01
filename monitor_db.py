"""实时监控微信 sns.db 行数变化, 用于观察滚动朋友圈是否触发服务器拉取"""
import sys, os, time, shutil, json
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import sqlcipher3

SNS_DIR = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
KEYS = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
TMP = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_monitor")
LOG = Path(r"C:\Users\c1135\Desktop\WECHAT\monitor_log.txt")
TARGET = 'wxid_p3v8v0jx3ino21'


def snapshot_counts():
    if TMP.exists():
        shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True, exist_ok=True)
    for n in ['sns.db', 'sns.db-wal', 'sns.db-shm']:
        s = SNS_DIR / n
        if s.exists():
            shutil.copy2(s, TMP / n)
    keys = json.loads(KEYS.read_text())
    enc = [v for k, v in keys.items() if 'sns' in k.lower()][0]['enc_key']
    conn = sqlcipher3.connect(str(TMP / 'sns.db'))
    cur = conn.cursor()
    cur.execute("PRAGMA cipher_compatibility = 4")
    cur.execute(f"PRAGMA key = \"x'{enc}'\"")
    cur.execute("PRAGMA cipher_page_size = 4096")
    cur.execute("PRAGMA kdf_iter = 256000")
    cur.execute("PRAGMA cipher_hmac_algorithm = HMAC_SHA512")
    cur.execute("PRAGMA cipher_fast_kdf_iter = 2")
    total = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    hers = cur.execute("SELECT COUNT(*) FROM SnsTimeLine WHERE user_name=?", (TARGET,)).fetchone()[0]
    top = cur.execute("SELECT COUNT(*) FROM SnsTopItem_1").fetchone()[0]
    conn.close()
    shutil.rmtree(TMP, ignore_errors=True)
    return total, hers, top


def main():
    interval = 15
    if len(sys.argv) > 1:
        interval = int(sys.argv[1])
    max_rounds = 240   # 15s * 240 = 60 分钟
    if len(sys.argv) > 2:
        max_rounds = int(sys.argv[2])

    print(f"开始监控 (每 {interval}s 一次, 最多 {max_rounds} 次)")
    print(f"日志: {LOG}")
    prev = None
    for i in range(max_rounds):
        try:
            total, hers, top = snapshot_counts()
            ts = datetime.now().strftime('%H:%M:%S')
            delta = ''
            if prev is not None:
                dt = total - prev[0]
                dh = hers - prev[1]
                if dt or dh:
                    delta = f"  ★变化 总{dt:+d} 她{dh:+d}"
            line = f"[{ts}] 总 {total}  她 {hers}  TopItem {top}{delta}"
            print(line, flush=True)
            with open(LOG, 'a', encoding='utf-8') as f:
                f.write(line + "\n")
            prev = (total, hers)
        except Exception as e:
            print(f"[{datetime.now():%H:%M:%S}] 读取失败: {str(e)[:60]}", flush=True)
        time.sleep(interval)
    print("监控结束")


if __name__ == '__main__':
    main()
