"""朋友圈恢复 v4: 自己找出微信主窗口并显示, 再驱动滚动"""
import sys, os, time, shutil, json, argparse, ctypes
from ctypes import wintypes
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SNS_DIR = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
KEYS = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
TMP = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_c4")

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
SW_SHOW, SW_RESTORE, SW_SHOWNORMAL = 5, 9, 1


def proc_name(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ''
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(h)
    return ''


def list_wx_windows():
    out = []
    def cb(hwnd, lp):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        pn = proc_name(pid.value)
        if 'weixin' not in pn and 'wechat' not in pn:
            return True
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        if cls.value.startswith('Qt51514QWindowIcon'):
            ln = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(ln + 2)
            user32.GetWindowTextW(hwnd, buf, ln + 2)
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            out.append({'hwnd': hwnd, 'title': buf.value,
                        'size': (r.right - r.left, r.bottom - r.top),
                        'rect': (r.left, r.top, r.right, r.bottom),
                        'visible': bool(user32.IsWindowVisible(hwnd))})
        return True
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out


def show_win(hwnd, x=80, y=40, w=1450, h=920):
    user32.ShowWindow(hwnd, SW_SHOW)
    user32.ShowWindow(hwnd, SW_RESTORE)
    time.sleep(0.3)
    user32.MoveWindow(hwnd, x, y, w, h, True)
    time.sleep(0.3)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.7)
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom), bool(user32.IsWindowVisible(hwnd))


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
    n = cur.execute("SELECT COUNT(*) FROM SnsTimeLine").fetchone()[0]
    conn.close()
    shutil.rmtree(TMP, ignore_errors=True)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batches', type=int, default=3)
    ap.add_argument('--per-batch', type=int, default=4)
    ap.add_argument('--delta', type=int, default=-600)
    ap.add_argument('--settle', type=float, default=1.5)
    args = ap.parse_args()

    print("=" * 70)
    print("朋友圈恢复 v4")
    print("=" * 70)

    wins = list_wx_windows()
    print(f"\n[1] 微信 QWindowIcon 窗口 {len(wins)} 个:")
    for w in wins:
        print(f"  hwnd={w['hwnd']:>9} vis={str(w['visible'])[:5]:>5} size={str(w['size']):>12} "
              f"rect={w['rect']} title={w['title']!r}")

    # 选最大的、标题含微信/Weixin 的
    cands = [w for w in wins if w['size'][0] > 700 and w['size'][1] > 500]
    if not cands:
        print("\n  没有尺寸足够大的微信窗口")
        return 1
    cands.sort(key=lambda w: -(w['size'][0] * w['size'][1]))
    target = cands[0]
    print(f"\n[2] 选择主窗口 hwnd={target['hwnd']} 并显示...")
    rect, vis = show_win(target['hwnd'])
    print(f"  显示后 rect={rect} visible={vis}")

    print("\n[3] 初始化 wechatauto...")
    from wechatauto import WeChat
    wx = WeChat()
    gui = getattr(wx, '_gui', None)
    print(f"  gui.main_hwnd = {getattr(gui, 'main_hwnd', None)}")

    t0 = live_count()
    print(f"\n[4] 基线 SnsTimeLine = {t0} 行")

    print("\n[5] SwitchToMoments...")
    try:
        print(f"  -> {bool(wx.SwitchToMoments())}")
    except Exception as e:
        print(f"  异常 {e}")
    time.sleep(4)

    m = wx.Moment
    hist = [t0]
    total_ok = 0
    print()
    for b in range(1, args.batches + 1):
        ok = 0
        for _ in range(args.per_batch):
            try:
                if m._scroll(delta=args.delta, times=1):
                    ok += 1
            except Exception as e:
                print(f"    err {e}")
                break
            time.sleep(args.settle)
        total_ok += ok
        t = live_count()
        print(f"  批{b}: 滚动成功 {ok}/{args.per_batch} | {t} 行 ({t-hist[-1]:+d})")
        hist.append(t)

    print("\n" + "=" * 70)
    print(f"{t0} → {hist[-1]} 行 ({hist[-1]-t0:+d}), 有效滚动 {total_ok}")
    print("=" * 70)
    Path(r"C:\Users\c1135\Desktop\WECHAT\scroll_recovery_log.json").write_text(
        json.dumps({'start': t0, 'end': hist[-1], 'delta': hist[-1]-t0,
                    'scrolls': total_ok, 'history': hist,
                    'time': datetime.now().isoformat()}, ensure_ascii=False, indent=1), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
