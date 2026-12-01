"""朋友圈恢复: 用 wechatauto 驱动微信滚动朋友圈, 触发服务器重新拉取

安全约束:
- 只做浏览和滚动, 不点赞、不评论、不发送任何内容
- 每批滚动后重新解密统计行数, 观察是否增加
"""
import sys, os, time, shutil, json, sqlite3, argparse
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SNS_DIR = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
KEYS = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
TMP = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_count")


def live_count():
    """重新解密微信库并返回 SnsTimeLine 行数(权威当前值)"""
    import sqlcipher3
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
    top = cur.execute("SELECT COUNT(*) FROM SnsTopItem_1").fetchone()[0]
    conn.close()
    shutil.rmtree(TMP, ignore_errors=True)
    return total, top


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batches', type=int, default=10, help='滚动批次数')
    ap.add_argument('--per-batch', type=int, default=5, help='每批滚动次数')
    ap.add_argument('--delta', type=int, default=-600, help='每次滚动像素')
    ap.add_argument('--settle', type=float, default=2.0, help='每次滚动后等待秒数')
    args = ap.parse_args()

    print("=" * 70)
    print("朋友圈恢复 - 驱动微信滚动以触发服务器拉取")
    print("=" * 70)

    t0, top0 = live_count()
    print(f"\n[基线] SnsTimeLine = {t0} 行, SnsTopItem_1 = {top0} 行")
    print(f"[基线时间] {datetime.now():%H:%M:%S}")

    print("\n初始化 wechatauto / 连接微信...")
    from wechatauto import WeChat
    wx = WeChat()
    print("  已连接")
    m = wx.Moment

    print("打开朋友圈窗口...")
    opened = False
    try:
        if hasattr(wx, 'SwitchToMoments'):
            opened = bool(wx.SwitchToMoments())
            print(f"  SwitchToMoments() -> {opened}")
    except Exception as e:
        print(f"  SwitchToMoments 失败: {e}")
    if not opened:
        for meth in ('OpenMoments', 'SwitchMoments', 'open_moments'):
            if hasattr(wx, meth):
                try:
                    getattr(wx, meth)()
                    print(f"  {meth}() 调用成功")
                    opened = True
                    break
                except Exception as e:
                    print(f"  {meth} 失败: {e}")
    if not opened:
        print("  ⚠ 无法自动打开朋友圈窗口，请手动点开微信的「朋友圈」页面")
    time.sleep(4)

    history = [(t0, top0)]
    for b in range(1, args.batches + 1):
        print(f"\n--- 第 {b}/{args.batches} 批 (滚 {args.per_batch} 次) ---")
        try:
            for i in range(args.per_batch):
                m._scroll(delta=args.delta, times=1)
                time.sleep(args.settle)
            print(f"  滚动完成")
        except Exception as e:
            print(f"  滚动出错: {e}")
            break

        # 每批结束后统计
        try:
            t, top = live_count()
            d = t - history[-1][0]
            print(f"  当前 SnsTimeLine = {t} 行 (本批 {d:+d}), SnsTopItem_1 = {top}")
            history.append((t, top))
        except Exception as e:
            print(f"  统计失败: {e}")

    tf, topf = history[-1]
    print("\n" + "=" * 70)
    print("结果")
    print("=" * 70)
    print(f"  起始: {t0} 行 / TopItem {top0}")
    print(f"  结束: {tf} 行 / TopItem {topf}")
    print(f"  变化: {tf - t0:+d} 行")
    print(f"\n  逐批记录:")
    for i, (t, top) in enumerate(history):
        print(f"    批{i}: {t} 行 (TopItem {top})")

    out = Path(r"C:\Users\c1135\Desktop\WECHAT\scroll_recovery_log.json")
    out.write_text(json.dumps({
        'start': t0, 'end': tf, 'delta': tf - t0,
        'history': [{'batch': i, 'rows': t, 'top': top} for i, (t, top) in enumerate(history)],
        'time': datetime.now().isoformat(),
    }, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"\n  日志: {out}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
