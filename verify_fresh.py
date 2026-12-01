import sys, sqlite3, json, urllib.request
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

decrypted = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")

print("=== 重新解密后的消息时效性 ===")
for db_file in sorted((decrypted / "message").glob("message_*.db")):
    if "fts" in db_file.name:
        continue
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Msg_%'").fetchall()
    max_ts = 0
    for (tbl,) in tables:
        try:
            row = cur.execute(f'SELECT MAX(create_time) FROM "{tbl}"').fetchone()
            if row and row[0] and row[0] > max_ts:
                max_ts = row[0]
        except:
            pass
    conn.close()
    if max_ts > 0:
        print(f"  {db_file.name}: latest={datetime.fromtimestamp(max_ts).strftime('%Y-%m-%d %H:%M:%S')}")

# Restart backend to pick up fresh data
print("\n=== 重启后端加载新数据 ===")
import subprocess, time
subprocess.run(["powershell", "-Command", "Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force"], capture_output=True)
time.sleep(3)
subprocess.Popen(
    ["python", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=r"C:\Users\c1135\Desktop\WECHAT\backend",
    creationflags=subprocess.CREATE_NO_WINDOW,
)
time.sleep(10)

# Test API with fresh data
print("\n=== API 验证 ===")
try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/sessions?limit=3', timeout=10)
    sessions = json.loads(r.read())
    for s in sessions[:3]:
        nick = s.get('remark') or s.get('nick_name') or s['username']
        ts = datetime.fromtimestamp(s['last_timestamp']).strftime('%m-%d %H:%M') if s.get('last_timestamp') else '?'
        print(f"  {nick}: {ts} | {(s.get('summary') or '')[:30]}")
except Exception as e:
    print(f"  Sessions FAIL: {e}")

# Check messages for a real user
for s in sessions:
    if s['username'] != 'notifymessage':
        uname = s['username']
        try:
            r = urllib.request.urlopen(f'http://127.0.0.1:8000/api/messages/{uname}?limit=3', timeout=15)
            msgs = json.loads(r.read())
            print(f"\n  Messages for {s.get('remark') or s.get('nick_name') or uname}:")
            for m in msgs:
                ts = datetime.fromtimestamp(m['timestamp']).strftime('%m-%d %H:%M') if m['timestamp'] else '?'
                content = (m.get('content') or '')[:40]
                print(f"    [{ts}] {content}")
        except Exception as e:
            print(f"  Messages FAIL: {e}")
        break

# Moments
try:
    r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=3', timeout=10)
    moments = json.loads(r.read())
    total_imgs = sum(len(m.get('images',[])) for m in moments)
    local_imgs = sum(1 for m in moments for i in m.get('images',[]) if i.get('local_id'))
    print(f"\n  Moments: {len(moments)} posts, {total_imgs} imgs ({local_imgs} local)")
    for m in moments[:2]:
        ct = datetime.fromtimestamp(m['create_time']).strftime('%m-%d %H:%M') if m.get('create_time') else '?'
        print(f"    [{ct}] {m['nick_name'][:12]}: {(m.get('text') or '')[:30]}")
except Exception as e:
    print(f"  Moments FAIL: {e}")
