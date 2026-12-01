"""对比: wechatauto MomentDB 看到的张瑜倩帖子数 vs 我们直接读 SnsTimeLine"""
import sys, re
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

wxids = {'wxid_dgcwvqv9jbxe19': 'Delayney-', 'wxid_p3v8v0jx3ino21': '晚夜玉衡'}

try:
    from wechatauto import WeChatDB, MomentDB
    db = WeChatDB()
    mdb = MomentDB(db)

    # Get a large batch and filter by her wxids
    moments = mdb.get_moments(limit=3000)
    print(f"wechatauto returned {len(moments)} total moments")

    for wxid, label in wxids.items():
        hers = [m for m in moments if m.get('username') == wxid]
        print(f"\n{label} ({wxid}): wechatauto sees {len(hers)} posts")
        for m in hers[:5]:
            ct = m.get('create_time', 0)
            ts = datetime.fromtimestamp(ct).strftime('%m-%d %H:%M') if ct else '?'
            imgs = len(m.get('images', []))
            txt = (m.get('text') or '')[:40]
            print(f"  [{ts}] imgs={imgs} | {txt}")

except Exception as e:
    print(f"wechatauto error: {e}")
    import traceback
    traceback.print_exc()
