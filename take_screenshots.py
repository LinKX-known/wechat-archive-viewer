import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    # 1. Chat page
    page.goto("http://127.0.0.1:3000", wait_until="networkidle", timeout=15000)
    page.wait_for_timeout(2000)
    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_chat.png")
    print("1. Chat page screenshot saved")

    # 2. Click on a session to see messages
    items = page.query_selector_all('[class*="cursor-pointer"]')
    for item in items:
        text = item.inner_text()
        if '陈文倩' in text or '孙李程' in text:
            item.click()
            break
    page.wait_for_timeout(2000)
    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_messages.png")
    print("2. Messages screenshot saved")

    # 3. Click moments tab
    tabs = page.query_selector_all('button')
    for tab in tabs:
        if '朋友圈' in tab.inner_text():
            tab.click()
            break
    page.wait_for_timeout(3000)
    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_moments.png")
    print("3. Moments screenshot saved")

    if errors:
        print(f"JS Errors: {errors}")
    else:
        print("No JS errors")

    browser.close()
