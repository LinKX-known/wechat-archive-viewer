import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    page.goto("http://127.0.0.1:3000", wait_until="networkidle", timeout=15000)
    page.wait_for_timeout(1000)

    # Click moments
    tabs = page.query_selector_all('button')
    for tab in tabs:
        if '朋友圈' in tab.inner_text():
            tab.click()
            break

    # Wait for moments to load
    page.wait_for_timeout(5000)

    # Wait for ALL images to finish loading (up to 60 seconds)
    print("Waiting for images to load...")
    for attempt in range(12):
        page.wait_for_timeout(5000)
        imgs = page.query_selector_all('img[src*="/api/image-proxy"]')
        loaded = sum(1 for img in imgs if img.evaluate('el => el.naturalWidth > 0'))
        total = len(imgs)
        print(f"  {(attempt+1)*5}s: {loaded}/{total} images loaded")
        if loaded > 0 and loaded == total:
            break
        if loaded > 0 and attempt >= 3:
            break  # Some loaded, good enough

    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_final.png")
    print("Screenshot saved")

    # Check details
    imgs = page.query_selector_all('img[src*="/api/"]')
    for img in imgs[:5]:
        src = img.get_attribute('src') or ''
        nw = img.evaluate('el => el.naturalWidth')
        nh = img.evaluate('el => el.naturalHeight')
        vis = img.is_visible()
        print(f"  {nw}x{nh} visible={vis} src={src[:80]}")

    browser.close()
