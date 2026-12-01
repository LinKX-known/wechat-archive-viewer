"""验证 MD5 到本地缓存文件的映射关系"""
import sys, hashlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'C:\Users\c1135\Desktop\WECHAT\backend')

import app.services.image_proxy as ip
ip._build_sns_cache_index()
idx = ip._sns_cache_index
print(f'Index size: {len(idx)}')

# Test MD5 values from MomentDB
test_md5s = [
    "ff20296f36162ad5de7931703835cb3d",
    "70637b8c2c27dd4f69492a1d88682d63",
    "68a118e6141a51787a1481e4fc9a1cb2",
    "f5d58be4b981b5b9afd29be892cac42e",
    "c6bc612a28d9c341ac8643436a2912ec",
    "dffed62ad954824c64bb446101191ee6",
    "9f6985449931eab60672950afe92ea1f",
]

for md5 in test_md5s:
    print(f'\nMD5: {md5} (len={len(md5)})')

    # Direct match
    if md5 in idx:
        print(f'  DIRECT MATCH: {idx[md5]}')
        continue

    # Try first 30 chars
    md5_30 = md5[:30]
    if md5_30 in idx:
        print(f'  FIRST 30 MATCH: {idx[md5_30]}')
        continue

    # Try last 30 chars
    md5_30_last = md5[-30:]
    if md5_30_last in idx:
        print(f'  LAST 30 MATCH: {idx[md5_30_last]}')
        continue

    # Try MD5 of the MD5 string
    md5_of_md5 = hashlib.md5(md5.encode()).hexdigest()
    if md5_of_md5 in idx:
        print(f'  MD5(MD5) MATCH: {md5_of_md5}')
        continue

    # Try first 30 of MD5(MD5)
    if md5_of_md5[:30] in idx:
        print(f'  MD5(MD5)[:30] MATCH: {md5_of_md5[:30]}')
        continue

    # Brute force: check all index keys for partial match
    partial = [k for k in idx if k[:8] == md5[:8]]
    if partial:
        print(f'  PARTIAL (first 8): {partial[:3]}')
        continue

    partial2 = [k for k in idx if k[-8:] == md5[-8:]]
    if partial2:
        print(f'  PARTIAL (last 8): {partial2[:3]}')
        continue

    print(f'  NO MATCH FOUND')

# Also: let's check what the local filenames actually are hashes OF
# Maybe they're MD5 of the CDN URL path?
print('\n=== Reverse: what are local filenames hashes of? ===')
sample_local = list(idx.keys())[:3]
for local_name in sample_local:
    print(f'\nLocal: {local_name}')
    # We can't easily reverse this, but let's check if any CDN URL in sns.db
    # has an MD5 that matches
    print(f'  (30-char hex, need to find what it hashes)')
