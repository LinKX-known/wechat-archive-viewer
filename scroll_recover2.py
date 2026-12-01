"""朋友圈恢复 v2: 先把微信窗口恢复到前台正确定位, 再驱动滚动拉取"""
import sys, os, time, shutil, json, argparse, ctypes
from ctypes import wintypes
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SNS_DIR = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
KEYS = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
TMP = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_count2")

user32 = ctypes.WinDLL('user32', use_last_error=True)
SW_RESTORE = 9
SW_SHOW = 5
HWND_TOP = 0


def fix_window(hwnd: int, x=60, y=40, w=1500, h=950) -> bool:
    """把窗口从屏幕外/最小化恢复到正常位置并置前"""
    try:
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.2)
        user32.MoveWindow(hwnd, x, y, w, h, True)
        time.sleep(0.2)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.4)
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        print(f"    窗口位置: ({r.left},{r.top})-({r.right},{r.bottom})")
        return r.left > -10000
    except Exception as e:
        print(f"    窗口修正失败: {e}")
        return False


def live_count():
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
    conn.close()
    shutil.rmtree(TMP, ignore_errors=True)
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batches', type=int, default=10)
    ap.add_argument('--per-batch', type=int, default=6)
    ap.add_argument('--delta', type=int, default=-600)
    ap.add_argument('--settle', type=float, default=2.0)
    ap.add_argument('--no-count', action='store_true', help='不每批统计(更快)')
    args = ap.parse_args()

    print("=" * 70)
    print("朋友圈恢复 v2")
    print("=" * 70)

    t0 = live_count()
    print(f"\n[基线] SnsTimeLine = {t0} 行  @ {datetime.now():%H:%M:%S}")

    from wechatauto import WeChat
    wx = WeChat()
    gui = getattr(wx, '_gui', None)
    hwnd = getattr(gui, 'main_hwnd', None) if gui else None
    print(f"\n微信主窗口 hwnd = {hwnd}")
    if hwnd:
        fix_window(hwnd)

    print("\n切换到朋友圈...")
    ok = False
    try:
        ok = bool(wx.SwitchToMoments())
    except Exception as e:
        print(f"  失败: {e}")
    print(f"  SwitchToMoments -> {ok}")
    time.sleep(4)

    m = wx.Moment
    # 尝试找到朋友圈子窗口并置前
    sns_hwnd = None
    try:
        w = m._find_sns_window(timeout=5)
        if w is not None:
            try:
                sns_hwnd = w.NativeWindowHandle
            except Exception:
                sns_hwnd = None
            print(f"  朋友圈窗口已找到 (hwnd={sns_hwnd})")
    except Exception as e:
        print(f"  查找朋友圈窗口异常: {e}")

    if sns_hwnd:
        fix_window(sns_hwnd, 100, 60, 1200, 900)
    elif hwnd:
        fix_window(hwnd)
    time.sleep(2)

    history = [t0]
    ok_scroll = 0
    for b in range(1, args.batches + 1):
        succ = 0
        for i in range(args.per_batch):
            try:
                r = m._scroll(delta=args.delta, times=1)
                if r:
                    succ += 1
            except Exception as e:
                print(f"    滚动异常: {e}")
                break
            time.sleep(args.settle)
        ok_scroll += succ
        line = f"  批{b}: 成功滚动 {succ}/{args.per_batch}"
        if not args.no_count:
            try:
                t = live_count()
                line += f" | SnsTimeLine {t} 行 ({t - history[-1]:+d})"
                history.append(t)
            except Exception as e:
                line += f" | 统计失败 {e}"
        print(line)

    tf = history[-1]
    print("\n" + "=" * 70)
    print(f"起始 {t0} 行 → 结束 {tf} 行  ({tf - t0:+d})")
    print(f"有效滚动次数: {ok_scroll}")
    print("=" * 70)

    out = Path(r"C:\Users\c1135\Desktop\WECHAT\scroll_recovery_log.json")
    out.write_text(json.dumps({
        'start': t0, 'end': tf, 'delta': tf - t0, 'scrolls': ok_scroll,
        'history': history, 'time': datetime.now().isoformat(),
    }, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"日志: {out}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
