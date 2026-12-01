"""朋友圈恢复 v3: 先在 win32 层把微信窗口移到屏幕内, 再初始化 wechatauto"""
import sys, os, time, shutil, json, argparse, ctypes
from ctypes import wintypes
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SNS_DIR = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns")
KEYS = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json")
TMP = Path(r"C:\Users\c1135\Desktop\WECHAT\tmp_count3")

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
SW_RESTORE = 9
SW_SHOWNORMAL = 1

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def find_weixin_windows():
    """找出所有 Weixin.exe 的顶层窗口及其标题"""
    result = []
    pids = {}
    for w in ctypes.cast(0, ctypes.POINTER(ctypes.c_void_p)),:
        pass

    def cb(hwnd, lparam):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        pids[hwnd] = pid.value
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 2)
            user32.GetWindowTextW(hwnd, buf, length + 2)
            title = buf.value
            if title:
                result.append((hwnd, pid.value, title))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return result, pids


def process_name(pid: int) -> str:
    PROCESS_QUERY_LIMITED = 0x1000
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED, False, pid)
    if not h:
        return ''
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(h)
    return ''


def move_window(hwnd, x=60, y=40, w=1480, h=940):
    user32.ShowWindow(hwnd, SW_RESTORE)
    time.sleep(0.3)
    user32.MoveWindow(hwnd, x, y, w, h, True)
    time.sleep(0.3)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.6)
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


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
    ap.add_argument('--batches', type=int, default=5)
    ap.add_argument('--per-batch', type=int, default=4)
    ap.add_argument('--delta', type=int, default=-600)
    ap.add_argument('--settle', type=float, default=1.5)
    args = ap.parse_args()

    print("=" * 70)
    print("朋友圈恢复 v3")
    print("=" * 70)

    print("\n[1] 查找微信窗口...")
    wins, _ = find_weixin_windows()
    cand = []
    for hwnd, pid, title in wins:
        pname = process_name(pid)
        if pname.startswith('weixin') or '微信' in title:
            cand.append((hwnd, pid, title, pname))
            print(f"  hwnd={hwnd} pid={pid} name={pname} title={title!r}")
    if not cand:
        print("  未找到微信窗口")
        return 1

    print("\n[2] 把微信窗口移到屏幕内...")
    for hwnd, pid, title, pname in cand:
        rect = move_window(hwnd)
        print(f"  hwnd={hwnd} -> rect={rect}")
        if rect[0] > -10000:
            print(f"  ✔ 窗口已归位")
            break

    time.sleep(1)

    print("\n[3] 初始化 wechatauto (此时窗口已在屏幕内)...")
    from wechatauto import WeChat
    wx = WeChat()
    gui = getattr(wx, '_gui', None)
    print(f"  gui.main_hwnd = {getattr(gui, 'main_hwnd', None)}")
    print(f"  gui.window_rect = {getattr(gui, 'window_rect', getattr(gui, 'rect', '?'))}")

    t0 = live_count()
    print(f"\n[4] 基线 SnsTimeLine = {t0} 行")

    print("\n[5] 切换到朋友圈...")
    ok = False
    try:
        ok = bool(wx.SwitchToMoments())
    except Exception as e:
        print(f"  异常: {e}")
    print(f"  SwitchToMoments -> {ok}")
    time.sleep(4)

    m = wx.Moment
    history = [t0]
    total_scroll_ok = 0
    print()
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
        total_scroll_ok += succ
        t = live_count()
        print(f"  批{b}: 滚动成功 {succ}/{args.per_batch} | SnsTimeLine {t} 行 ({t - history[-1]:+d})")
        history.append(t)

    print("\n" + "=" * 70)
    print(f"结果: {t0} → {history[-1]} 行 ({history[-1] - t0:+d}), 有效滚动 {total_scroll_ok} 次")
    print("=" * 70)
    Path(r"C:\Users\c1135\Desktop\WECHAT\scroll_recovery_log.json").write_text(
        json.dumps({'start': t0, 'end': history[-1], 'delta': history[-1] - t0,
                    'scrolls': total_scroll_ok, 'history': history,
                    'time': datetime.now().isoformat()}, ensure_ascii=False, indent=1), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
