import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    # Track all network requests
    img_requests = []
    def on_response(response):
        url = response.url
        if '/api/image-proxy' in url or '/api/media/' in url:
            img_requests.append({
                'url': url[:120],
                'status': response.status,
                'size': int(response.headers.get('content-length', 0)),
                'type': response.headers.get('content-type', '?'),
            })

    page.on("response", on_response)

    page.goto("http://127.0.0.1:3000", wait_until="networkidle", timeout=15000)
    page.wait_for_timeout(1000)

    # Click moments
    tabs = page.query_selector_all('button')
    for tab in tabs:
        if '朋友圈' in tab.inner_text():
            tab.click()
            break

    page.wait_for_timeout(8000)

    # Scroll to load more
    right = page.query_selector('[class*="flex-1 overflow-y-auto"]')
    if right:
        right.evaluate('el => el.scrollTop = 600')
    page.wait_for_timeout(10000)

    print(f"Image API requests: {len(img_requests)}")
    for req in img_requests[:15]:
        status_icon = 'OK' if req['status'] == 200 else 'FAIL'
        print(f"  [{status_icon}] {req['status']} {req['size']:>7}b {req['type'][:20]} {req['url'][:80]}")

    # Check actual img elements
    imgs = page.query_selector_all('img[src*="/api/"]')
    print(f"\nImg elements with /api/ src: {len(imgs)}")
    for img in imgs[:10]:
        src = img.get_attribute('src') or ''
        natural = img.evaluate('el => el.naturalWidth')
        displayed = img.is_visible()
        print(f"  natural={natural} visible={displayed} src={src[:80]}")

    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_debug.png")
    browser.close()
