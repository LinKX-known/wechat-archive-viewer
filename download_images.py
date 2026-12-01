"""
批量下载朋友圈图片到本地缓存
用法: python download_images.py [--limit 100] [--workers 4]

说明:
- 微信朋友圈CDN图片有时效性，部分已过期无法下载
- 能下载的图片会缓存到 backend/image_cache/ 目录
- 建议在微信PC客户端在线时运行，成功率更高
- 已缓存的图片不会重复下载
"""
import sys
import os
import json
import argparse
import urllib.request
import ssl
import hashlib
import re
import sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.stdout.reconfigure(encoding='utf-8')

# 配置
DECRYPTED_DB = r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns\sns.db'
CACHE_DIR = Path(__file__).parent / 'backend' / 'image_cache'
CACHE_DIR.mkdir(parents=True, exist_ok=True)

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


def cache_path(url: str) -> Path:
    h = hashlib.md5(url.encode()).hexdigest()
    return CACHE_DIR / h[:2] / h


def is_cached(url: str) -> bool:
    p = cache_path(url)
    return p.exists() and p.stat().st_size > 0


def download_one(url: str) -> tuple:
    """下载单张图片，返回 (url, success, size)"""
    if is_cached(url):
        return (url, True, cache_path(url).stat().st_size)

    urls_to_try = [url]
    if url.startswith("http://"):
        urls_to_try.append("https://" + url[7:])
    if "szmmsns.qpic.cn" in url:
        urls_to_try.append(url.replace("szmmsns", "shmmsns"))

    for try_url in urls_to_try:
        try:
            req = urllib.request.Request(try_url, headers=HEADERS)
            resp = urllib.request.urlopen(req, timeout=10, context=ctx)
            data = resp.read()
            if len(data) > 100:
                cp = cache_path(url)
                cp.parent.mkdir(parents=True, exist_ok=True)
                cp.write_bytes(data)
                return (url, True, len(data))
        except Exception:
            continue

    return (url, False, 0)


def extract_urls_from_xml(content: str) -> list:
    """从朋友圈XML中提取所有图片URL"""
    urls = []
    # Match <url ...>http://...</url> and <thumb ...>http://...</thumb>
    for pattern in [r'<url[^>]*>(https?://[^<]+)</url>', r'<thumb[^>]*>(https?://[^<]+)</thumb>']:
        urls.extend(re.findall(pattern, content))
    # Filter to image CDN URLs only
    return [u for u in urls if 'qpic.cn' in u or 'mmsns' in u]


def main():
    parser = argparse.ArgumentParser(description='批量下载朋友圈图片')
    parser.add_argument('--limit', type=int, default=200, help='处理的朋友圈条数')
    parser.add_argument('--workers', type=int, default=4, help='并发下载线程数')
    args = parser.parse_args()

    print(f'📱 朋友圈图片批量下载工具')
    print(f'   数据库: {DECRYPTED_DB}')
    print(f'   缓存目录: {CACHE_DIR}')
    print(f'   限制: {args.limit} 条朋友圈, {args.workers} 并发')
    print()

    # 读取朋友圈数据
    conn = sqlite3.connect(DECRYPTED_DB)
    rows = conn.execute(
        'SELECT content FROM SnsTimeLine ORDER BY tid DESC LIMIT ?', (args.limit,)
    ).fetchall()
    conn.close()

    # 提取所有URL
    all_urls = set()
    for (content,) in rows:
        if content:
            all_urls.update(extract_urls_from_xml(content))

    print(f'   找到 {len(all_urls)} 个唯一图片URL')

    # 检查已缓存
    already_cached = sum(1 for u in all_urls if is_cached(u))
    to_download = [u for u in all_urls if not is_cached(u)]
    print(f'   已缓存: {already_cached}, 需下载: {len(to_download)}')
    print()

    if not to_download:
        print('✅ 所有图片已缓存！')
        return

    # 并发下载
    success = 0
    failed = 0
    total_size = 0

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(download_one, url): url for url in to_download}
        for i, future in enumerate(as_completed(futures), 1):
            url, ok, size = future.result()
            if ok:
                success += 1
                total_size += size
            else:
                failed += 1

            if i % 20 == 0 or i == len(to_download):
                print(f'   进度: {i}/{len(to_download)} | 成功: {success} | 失败: {failed} | 大小: {total_size/1024/1024:.1f}MB')

    print()
    print(f'✅ 完成！成功: {success}, 失败: {failed} (CDN过期)')
    print(f'   缓存大小: {total_size/1024/1024:.1f}MB')
    print(f'   缓存目录: {CACHE_DIR}')


if __name__ == '__main__':
    main()
