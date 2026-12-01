import sys, struct, sqlite3
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')
from app.services.wal_decrypt import _decrypt_page, PAGE_SZ, FRAME_HDR_SZ

sns_db = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db")
wal = Path(r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db-wal")

import json
keys = json.loads(Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\all_keys.json").read_text())
enc_key = bytes.fromhex([v for k,v in keys.items() if 'sns' in k.lower()][0]['enc_key'])

with open(wal, "rb") as f:
    wal_data = f.read()

wal_hdr = wal_data[:32]
_, _, _, _, wsalt1, wsalt2, _, _ = struct.unpack(">8I", wal_hdr)

one_frame = FRAME_HDR_SZ + PAGE_SZ
num_frames = (len(wal_data) - 32) // one_frame

# Find valid frames (match WAL header salt) and collect latest page per pgno
latest_pages = {}
valid_count = 0
for i in range(num_frames):
    off = 32 + i * one_frame
    pgno, commit, fsalt1, fsalt2 = struct.unpack(">IIII", wal_data[off:off+16])
    if fsalt1 == wsalt1 and fsalt2 == wsalt2:
        frame_data = wal_data[off+FRAME_HDR_SZ: off+FRAME_HDR_SZ+PAGE_SZ]
        latest_pages[pgno] = frame_data
        valid_count += 1

print(f"Valid frames: {valid_count}, unique pages: {len(latest_pages)}")
print(f"Page numbers: {sorted(latest_pages.keys())[:20]}... max={max(latest_pages.keys())}")

# Try decrypting a valid frame page (e.g., pgno=23012 which had commit)
for pgno in list(sorted(latest_pages.keys()))[:3]:
    page = latest_pages[pgno]
    print(f"\n--- Page {pgno} ---")
    print(f"  Raw first 32 hex: {page[:32].hex()}")
    # The reserve area (last 80 bytes) should contain IV(16)+HMAC(64)
    iv = page[PAGE_SZ-PAGE_SZ+PAGE_SZ-80: PAGE_SZ-80+16]
    print(f"  IV from reserve: {iv.hex()}")
    dec = _decrypt_page(enc_key, page, pgno)
    print(f"  Decrypted first 32 hex: {dec[:32].hex()}")
    # Check if it looks like a valid SQLite btree page
    # Byte 0 = page type (0x0d=leaf table, 0x05=interior table, etc.)
    # For pgno=1 byte 0-15 is magic; for others byte 0 is page type
    if pgno == 1:
        print(f"  Magic: {dec[:16]}")
    else:
        print(f"  Page type byte: {dec[0]:#x} (0x0d=leaf-table, 0x05=int-table, 0x0a=leaf-index)")
