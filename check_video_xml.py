import sys, sqlite3, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

decrypted = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted")
conn = sqlite3.connect(str(decrypted / "sns" / "sns.db"))
conn.text_factory = bytes
cur = conn.cursor()

# Find posts with videos
rows = cur.execute("""
    SELECT tid, content FROM SnsTimeLine
    WHERE content LIKE '%snsvideodownload%' OR content LIKE '%<type>6</type>%'
    ORDER BY tid DESC LIMIT 5
""").fetchall()

for tid, content in rows:
    if isinstance(content, bytes):
        content = content.decode('utf-8', errors='replace')

    print(f'\n=== tid={tid} ===')

    # Show all media blocks
    for i, block in enumerate(re.findall(r'<media>([\s\S]*?)</media>', content)):
        print(f'\n  Media block {i}:')
        # Show key fields
        type_m = re.search(r'<type>(\d+)</type>', block)
        url_m = re.search(r'<url[^>]*>(https?://[^<]+)</url>', block)
        thumb_m = re.search(r'<thumb[^>]*>(https?://[^<]+)</thumb>', block)
        token_m = re.search(r'<token>([^<]*)</token>', block)
        key_m = re.search(r'<key>([^<]*)</key>', block)
        size_m = re.search(r'<size[^>]*>', block)

        print(f'    type: {type_m.group(1) if type_m else "?"}')
        print(f'    url: {(url_m.group(1) if url_m else "?")[:80]}')
        print(f'    thumb: {(thumb_m.group(1) if thumb_m else "?")[:80]}')
        print(f'    token: {token_m.group(1) if token_m else "NOT FOUND"}')
        print(f'    key: {key_m.group(1) if key_m else "NOT FOUND"}')
        print(f'    size tag: {size_m.group(0)[:80] if size_m else "NOT FOUND"}')

        # Also check url tag attributes for token
        url_tag = re.search(r'<url([^>]*)>', block)
        if url_tag:
            attrs = url_tag.group(1)
            t_in_attrs = re.search(r'token="([^"]*)"', attrs)
            k_in_attrs = re.search(r'key="([^"]*)"', attrs)
            print(f'    url attr token: {t_in_attrs.group(1)[:30] if t_in_attrs else "none"}...')
            print(f'    url attr key: {k_in_attrs.group(1) if k_in_attrs else "none"}')

    # Check for enc key (video encryption key)
    enc_m = re.search(r'<enc\s+key="(\d+)"', content)
    if enc_m:
        print(f'\n  enc key (video): {enc_m.group(1)}')

    # Show raw XML snippet around video URL
    vid_pos = content.find('snsvideodownload')
    if vid_pos > 0:
        snippet = content[max(0,vid_pos-200):vid_pos+200]
        print(f'\n  Raw XML around video URL:')
        print(f'  ...{snippet}...')

conn.close()
