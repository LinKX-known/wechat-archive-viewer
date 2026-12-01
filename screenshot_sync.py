import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    page.goto("http://127.0.0.1:3000", wait_until="domcontentloaded", timeout=15000)
    page.wait_for_timeout(3000)
    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_sync_chat.png")
    print("Chat page saved")

    # Click moments
    for tab in page.query_selector_all('button'):
        if '朋友圈' in tab.inner_text():
            tab.click()
            break
    page.wait_for_timeout(5000)
    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_sync_moments.png")
    print("Moments page saved")

    browser.close()
