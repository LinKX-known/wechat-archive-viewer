"""
支持 WAL 的 SQLCipher 4 数据库解密器

SQLCipher WAL frame 格式:
  [4B pgno BE][4B commit_seq BE][4B salt1][4B salt2][32B hmac][PAGE_SZ bytes data]
  frame total = 24 + PAGE_SZ

策略:
1. 先解密主 .db 文件的所有页面
2. 解析 -wal 文件, 按顺序应用其中的页面(后写的覆盖先写的)
3. 输出包含最新数据的完整明文 DB
"""
import hashlib
import hmac as hmac_mod
import os
import struct
from typing import Optional

PAGE_SZ = 4096
SALT_SZ = 16
RESERVE_SZ = 80
IV_SZ = 16
HMAC_SZ = 64
KEY_SZ = 32
FRAME_HDR_SZ = 24
# Standard SQLite page-1 header (first 16 bytes magic), replaces the salt in output
SQLITE_HDR = b"SQLite format 3\x00"


def _aes_cbc_decrypt(key: bytes, iv: bytes, data: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    dec = cipher.decryptor()
    return dec.update(data) + dec.finalize()


def _decrypt_page(enc_key: bytes, page_data: bytes, pgno: int) -> bytes:
    """Decrypt a SQLCipher 4 page and produce a standard plaintext SQLite page.

    Output layout matches wcdb-key-tool: decrypted body + zeroed reserve.
    For page 1, the first 16 bytes (salt) are replaced with the SQLite magic header.
    """
    iv = page_data[PAGE_SZ - RESERVE_SZ: PAGE_SZ - RESERVE_SZ + IV_SZ]
    if pgno == 1:
        encrypted = page_data[SALT_SZ: PAGE_SZ - RESERVE_SZ]
        decrypted = _aes_cbc_decrypt(enc_key, iv, encrypted)
        return bytes(SQLITE_HDR + decrypted + b"\x00" * RESERVE_SZ)
    else:
        encrypted = page_data[: PAGE_SZ - RESERVE_SZ]
        decrypted = _aes_cbc_decrypt(enc_key, iv, encrypted)
        return decrypted + b"\x00" * RESERVE_SZ


def decrypt_database_with_wal(db_path: str, out_path: str, enc_key: bytes) -> dict:
    """
    Decrypt a SQLCipher 4 database including its WAL file.

    Returns stats dict: {"pages_main": int, "pages_wal": int, "wal_frames": int}
    """
    file_size = os.path.getsize(db_path)
    total_pages = file_size // PAGE_SZ

    with open(db_path, "rb") as f:
        main_data = bytearray(f.read())

    # Decrypt all pages of main db
    aes_key = enc_key
    decrypted_pages: dict[int, bytes] = {}
    for pgno in range(1, total_pages + 1):
        page = main_data[(pgno - 1) * PAGE_SZ: pgno * PAGE_SZ]
        if len(page) < PAGE_SZ:
            page = page + b"\x00" * (PAGE_SZ - len(page))
        decrypted_pages[pgno] = _decrypt_page(aes_key, page, pgno)

    # Process WAL if exists
    wal_path = db_path + "-wal"
    wal_frames = 0
    max_pgno = total_pages

    if os.path.exists(wal_path):
        wal_size = os.path.getsize(wal_path)
        one_frame_sz = FRAME_HDR_SZ + PAGE_SZ

        with open(wal_path, "rb") as f:
            wal_data = f.read()

        # Get salt from page 1 of main db (first 16 bytes)
        main_salt = main_data[:SALT_SZ]
        salt1_expect = struct.unpack(">I", main_salt[0:4])[0]
        salt2_expect = struct.unpack(">I", main_salt[4:8])[0]

        num_frames = (wal_size - 32) // one_frame_sz if wal_size > 32 else 0

        for i in range(num_frames):
            frame_off = 32 + i * one_frame_sz
            hdr = wal_data[frame_off:frame_off + FRAME_HDR_SZ]
            if len(hdr) < FRAME_HDR_SZ:
                break

            pgno, commit_seq, salt1, salt2 = struct.unpack(">IIII", hdr[:16])
            frame_data = wal_data[frame_off + FRAME_HDR_SZ: frame_off + FRAME_HDR_SZ + PAGE_SZ]

            if len(frame_data) < PAGE_SZ:
                continue

            # Verify salt matches current DB generation
            if salt1 != salt1_expect or salt2 != salt2_expect:
                continue

            if pgno == 0:
                continue

            decrypted_pages[pgno] = _decrypt_page(aes_key, frame_data, pgno)
            if pgno > max_pgno:
                max_pgno = pgno
            wal_frames += 1

    # Write output
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        for pgno in range(1, max_pgno + 1):
            if pgno in decrypted_pages:
                f.write(decrypted_pages[pgno])
            else:
                f.write(b"\x00" * PAGE_SZ)

    return {
        "pages_main": total_pages,
        "pages_final": max_pgno,
        "wal_frames": wal_frames,
    }
