import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    # Go to moments
    page.goto("http://127.0.0.1:3000", wait_until="networkidle", timeout=15000)
    page.wait_for_timeout(1000)

    # Click moments tab
    tabs = page.query_selector_all('button')
    for tab in tabs:
        if '朋友圈' in tab.inner_text():
            tab.click()
            break

    # Wait for moments to load
    page.wait_for_timeout(5000)

    # Scroll down to see more posts with images
    right_panel = page.query_selector('[class*="flex-1 overflow-y-auto"]')
    if right_panel:
        right_panel.evaluate('el => el.scrollTop = 800')
    page.wait_for_timeout(8000)  # Wait for images to load (WASM decrypt takes time)

    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_moments_scrolled.png")
    print("Scrolled moments screenshot saved")

    # Check how many images loaded successfully
    imgs = page.query_selector_all('img[src*="/api/image-proxy"], img[src*="/api/media/"]')
    loaded = 0
    failed = 0
    for img in imgs:
        natural = img.evaluate('el => el.naturalWidth')
        if natural > 0:
            loaded += 1
        else:
            failed += 1
    print(f"Images: {loaded} loaded, {failed} failed out of {len(imgs)} total")

    browser.close()
