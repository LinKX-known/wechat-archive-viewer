import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')
from app.services.sns_service import SnsService

svc = SnsService()
svc._do_preload()

for m in svc._all_moments:
    if m.get('videos'):
        v = m['videos'][0]
        nick = m['nick_name'][:12]
        print(f'Video from {nick}:')
        for k, val in v.items():
            sv = str(val)[:100] if val else 'empty'
            print(f'  {k}: {sv}')

        # Also show the raw XML for this post to debug
        import sqlite3, re
        from pathlib import Path
        conn = sqlite3.connect(str(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db")))
        row = conn.execute("SELECT content FROM SnsTimeLine WHERE tid=?", (m['tid'],)).fetchone()
        conn.close()
        if row:
            content = row[0] if isinstance(row[0], str) else row[0].decode('utf-8', errors='replace')
            # Find video URL in XML
            vid_pos = content.find('snsvideodownload')
            if vid_pos > 0:
                snippet = content[max(0,vid_pos-100):vid_pos+300]
                print(f'\n  Raw XML around video:')
                print(f'  {snippet[:400]}')
        break
