"""全面诊断：截图 + API数据检查 + 数据库时效性"""
import sys, time, json, urllib.request, sqlite3, os
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

# === 1. 检查解密数据库的时效性 ===
print("=" * 60)
print("1. 解密数据库时效性检查")
print("=" * 60)

decrypted_dir = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
original_dir = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage")

# Check session.db timestamps
for label, db_path in [("解密版", decrypted_dir / "session" / "session.db"),
                        ("原始版(加密)", original_dir / "session" / "session.db")]:
    if db_path.exists():
        mtime = datetime.fromtimestamp(db_path.stat().st_mtime)
        size = db_path.stat().st_size
        print(f"  {label} session.db: {mtime.strftime('%Y-%m-%d %H:%M:%S')} ({size/1024/1024:.1f}MB)")
    else:
        print(f"  {label} session.db: NOT FOUND")

# Check message db timestamps
for label, base in [("解密版", decrypted_dir / "message"),
                     ("原始版", original_dir / "message")]:
    if base.exists():
        dbs = sorted(base.glob("message_*.db"))
        if dbs:
            latest = max(dbs, key=lambda f: f.stat().st_mtime)
            mtime = datetime.fromtimestamp(latest.stat().st_mtime)
            print(f"  {label} messages: latest={latest.name} modified {mtime.strftime('%Y-%m-%d %H:%M:%S')}")

# Check latest message timestamp in decrypted DB
print("\n  解密DB中最新消息时间:")
for db_file in sorted((decrypted_dir / "message").glob("message_*.db")):
    if "fts" in db_file.name:
        continue
    try:
        conn = sqlite3.connect(str(db_file))
        cur = conn.cursor()
        tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Msg_%'").fetchall()
        max_ts = 0
        for (tbl,) in tables[:5]:  # Check first 5 tables
            try:
                row = cur.execute(f'SELECT MAX(create_time) FROM "{tbl}"').fetchone()
                if row and row[0] and row[0] > max_ts:
                    max_ts = row[0]
            except:
                pass
        conn.close()
        if max_ts > 0:
            print(f"    {db_file.name}: latest msg at {datetime.fromtimestamp(max_ts).strftime('%Y-%m-%d %H:%M:%S')}")
    except Exception as e:
        print(f"    {db_file.name}: error {e}")

# === 2. API 数据检查 ===
print("\n" + "=" * 60)
print("2. API 数据检查")
print("=" * 60)

# Sessions
r = urllib.request.urlopen('http://127.0.0.1:8000/api/sessions?limit=5', timeout=10)
sessions = json.loads(r.read())
print(f"  Sessions: {len(sessions)} returned")
for s in sessions[:3]:
    nick = s.get('remark') or s.get('nick_name') or s['username']
    ts = s.get('last_timestamp', 0)
    ts_str = datetime.fromtimestamp(ts).strftime('%m-%d %H:%M') if ts else '?'
    print(f"    {nick}: last_msg={ts_str}")

# Messages for first real user (not notifymessage)
real_user = None
for s in sessions:
    if s['username'] != 'notifymessage':
        real_user = s['username']
        break

if real_user:
    r = urllib.request.urlopen(f'http://127.0.0.1:8000/api/messages/{real_user}?limit=5', timeout=15)
    msgs = json.loads(r.read())
    print(f"\n  Messages for {real_user}: {len(msgs)} returned")
    for m in msgs[-3:]:
        ts_str = datetime.fromtimestamp(m['timestamp']).strftime('%m-%d %H:%M') if m['timestamp'] else '?'
        content = (m.get('content') or '')[:50]
        print(f"    [{ts_str}] type={m['msg_type']} self={m['is_self']} {content}")

# Moments
r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=5', timeout=10)
moments = json.loads(r.read())
print(f"\n  Moments: {len(moments)} returned")
total_imgs = sum(len(m.get('images', [])) for m in moments)
local_imgs = sum(1 for m in moments for i in m.get('images', []) if i.get('local_id'))
print(f"    Images: {total_imgs} total, {local_imgs} with local_id")

# === 3. Playwright 截图 ===
print("\n" + "=" * 60)
print("3. 页面截图")
print("=" * 60)

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        # Screenshot 1: Chat page (default)
        page.goto("http://127.0.0.1:3000", wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(2000)
        page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\diag_chat.png")
        print("  diag_chat.png saved")

        # Click on first real session
        if real_user:
            # Find and click the session
            els = page.query_selector_all('[class*="cursor-pointer"]')
            for el in els:
                text = el.inner_text()
                if real_user[:6] in text or (sessions[1].get('remark') or sessions[1].get('nick_name', ''))[:4] in text:
                    el.click()
                    break
            page.wait_for_timeout(2000)
            page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\diag_messages.png")
            print("  diag_messages.png saved")

        # Screenshot 2: Moments page
        # Click moments tab
        tabs = page.query_selector_all('button')
        for tab in tabs:
            if '朋友圈' in tab.inner_text():
                tab.click()
                break
        page.wait_for_timeout(3000)
        page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\diag_moments.png")
        print("  diag_moments.png saved")

        if errors:
            print(f"\n  JS ERRORS: {errors}")
        else:
            print("\n  No JS errors")

        browser.close()
except Exception as e:
    print(f"  Playwright error: {e}")

print("\n" + "=" * 60)
print("诊断完成")
print("=" * 60)
