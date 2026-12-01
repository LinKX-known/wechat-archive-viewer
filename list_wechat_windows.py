"""列出所有 Weixin.exe 的窗口及矩形, 找出真正可见的主窗口"""
import ctypes, os, sys
from ctypes import wintypes
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

def pname(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ''
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value)
    finally:
        kernel32.CloseHandle(h)
    return ''

rows = []
def cb(hwnd, lp):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    pn = pname(pid.value)
    if 'weixin' not in pn.lower() and 'wechat' not in pn.lower():
        return True
    ln = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(ln + 2)
    user32.GetWindowTextW(hwnd, buf, ln + 2)
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    rows.append({
        'hwnd': hwnd, 'pid': pid.value, 'proc': pn,
        'title': buf.value, 'cls': cls.value,
        'visible': bool(user32.IsWindowVisible(hwnd)),
        'iconic': bool(user32.IsIconic(hwnd)),
        'rect': (r.left, r.top, r.right, r.bottom),
        'size': (r.right - r.left, r.bottom - r.top),
    })
    return True

user32.EnumWindows(WNDENUMPROC(cb), 0)

print(f"找到 {len(rows)} 个微信窗口\n")
print(f"{'hwnd':>10} {'vis':>4} {'ico':>4} {'pid':>7}  {'size':>12}  {'rect':<28} class / title")
print("-" * 110)
for r in sorted(rows, key=lambda x: -x['size'][0]*x['size'][1]):
    print(f"{r['hwnd']:>10} {str(r['visible'])[:4]:>4} {str(r['iconic'])[:4]:>4} {r['pid']:>7}  "
          f"{str(r['size']):>12}  {str(r['rect']):<28} {r['cls'][:28]} | {r['title'][:30]}")

# 尝试恢复屏幕外窗口
print("\n=== 尝试恢复屏幕外窗口 ===")
SW_RESTORE = 9
for r in rows:
    if r['rect'][0] <= -10000 and r['size'][0] > 400:
        print(f"  恢复 hwnd={r['hwnd']} (当前 {r['rect']})")
        user32.ShowWindow(r['hwnd'], SW_RESTORE)
        user32.MoveWindow(r['hwnd'], 80, 50, 1480, 940, True)
        user32.SetForegroundWindow(r['hwnd'])
        import time; time.sleep(0.8)
        rr = wintypes.RECT()
        user32.GetWindowRect(r['hwnd'], ctypes.byref(rr))
        print(f"    恢复后 rect=({rr.left},{rr.top},{rr.right},{rr.bottom})")
