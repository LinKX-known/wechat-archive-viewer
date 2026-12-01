import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    page.goto("http://127.0.0.1:3000", wait_until="domcontentloaded", timeout=15000)
    page.wait_for_timeout(2000)

    # Click moments
    tabs = page.query_selector_all('button')
    for tab in tabs:
        if '朋友圈' in tab.inner_text():
            tab.click()
            break

    page.wait_for_timeout(5000)

    # Check key value in browser JS
    key_check = page.evaluate("""async () => {
        const r = await fetch('/api/moments?limit=1');
        const data = await r.json();
        const img = data[0]?.images?.[0];
        return img ? { key: img.key, keyType: typeof img.key, token: img.token?.substring(0,20) } : null;
    }""")
    print(f"Browser sees key: {key_check}")

    # Wait for images
    print("Waiting for images...")
    for i in range(6):
        page.wait_for_timeout(5000)
        imgs = page.query_selector_all('img[src*="/api/image-proxy"]')
        loaded = sum(1 for img in imgs if img.evaluate('el => el.naturalWidth > 0'))
        total = len(imgs)
        print(f"  {(i+1)*5}s: {loaded}/{total} loaded")
        if loaded > 0:
            break

    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_keyfix.png")
    print("Screenshot saved")

    browser.close()
