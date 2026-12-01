"""Benchmark image/video loading speed"""
import sys, json, urllib.request, urllib.parse, time, concurrent.futures
sys.stdout.reconfigure(encoding='utf-8')

r = urllib.request.urlopen('http://127.0.0.1:8000/api/moments?limit=30', timeout=15)
moments = json.loads(r.read())

# Collect all image URLs with tokens
tasks = []
for m in moments:
    for img in m.get('images', []):
        if img.get('token') and img.get('key'):
            url = img.get('url', '')
            token = img.get('token', '')
            key = img.get('key', '')
            safe_url = urllib.parse.quote(url, safe='')
            safe_token = urllib.parse.quote(token, safe='')
            proxy = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}'
            tasks.append((proxy, m['nick_name'][:8], 'image'))
    for v in m.get('videos', []):
        if v.get('token') and v.get('key') and not v.get('too_large'):
            url = v.get('url', '')
            token = v.get('token', '')
            key = v.get('key', '')
            safe_url = urllib.parse.quote(url, safe='')
            safe_token = urllib.parse.quote(token, safe='')
            proxy = f'http://127.0.0.1:8000/api/image-proxy?url={safe_url}&token={safe_token}&key={key}&is_video=true'
            tasks.append((proxy, m['nick_name'][:8], 'video'))

print(f'Total media to load: {len(tasks)} ({sum(1 for t in tasks if t[2]=="image")} images, {sum(1 for t in tasks if t[2]=="video")} videos)')

def fetch_one(args):
    url, nick, typ = args
    t0 = time.time()
    try:
        r = urllib.request.urlopen(url, timeout=30)
        d = r.read()
        elapsed = time.time() - t0
        return (nick, typ, len(d), elapsed, True)
    except Exception as e:
        elapsed = time.time() - t0
        return (nick, typ, 0, elapsed, False)

# Sequential test (first 10)
print('\n=== Sequential (first 10) ===')
for task in tasks[:10]:
    result = fetch_one(task)
    status = 'OK' if result[4] else 'FAIL'
    print(f'  [{status}] {result[1]:5s} {result[0]:8s} {result[2]:>8} bytes in {result[3]:.1f}s')

# Parallel test (all)
print(f'\n=== Parallel (all {len(tasks)}, 8 workers) ===')
t0 = time.time()
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
    results = list(executor.map(fetch_one, tasks))
total_time = time.time() - t0

ok = [r for r in results if r[4]]
fail = [r for r in results if not r[4]]
times = [r[3] for r in ok]

print(f'  Total: {total_time:.1f}s for {len(ok)} OK, {len(fail)} FAIL')
if times:
    print(f'  Per-item: avg={sum(times)/len(times):.1f}s min={min(times):.1f}s max={max(times):.1f}s median={sorted(times)[len(times)//2]:.1f}s')
    print(f'  Throughput: {sum(r[2] for r in ok)/1024/1024:.1f} MB in {total_time:.1f}s = {sum(r[2] for r in ok)/1024/1024/total_time:.1f} MB/s')

# Breakdown by type
img_times = [r[3] for r in ok if r[1] == 'image']
vid_times = [r[3] for r in ok if r[1] == 'video']
if img_times:
    print(f'  Images: avg={sum(img_times)/len(img_times):.1f}s ({len(img_times)} items)')
if vid_times:
    print(f'  Videos: avg={sum(vid_times)/len(vid_times):.1f}s ({len(vid_times)} items)')

# Show slowest items
slowest = sorted(ok, key=lambda r: r[3], reverse=True)[:5]
print(f'\n  Slowest 5:')
for r in slowest:
    print(f'    {r[0]:8s} {r[1]:5s} {r[2]:>8} bytes in {r[3]:.1f}s')
