import sys, time
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    page.goto("http://127.0.0.1:3000", wait_until="domcontentloaded", timeout=15000)
    page.wait_for_timeout(2000)

    # Click moments
    for tab in page.query_selector_all('button'):
        if '朋友圈' in tab.inner_text():
            tab.click()
            break

    page.wait_for_timeout(5000)

    # Count initial cards
    cards = page.query_selector_all('[class*="glass rounded-2xl"]')
    print(f"Initial cards: {len(cards)}")

    # Scroll down multiple times
    right = page.query_selector('[class*="flex-1 overflow-y-auto"]')
    for i in range(5):
        if right:
            right.evaluate('el => el.scrollTop += 2000')
        page.wait_for_timeout(3000)
        cards = page.query_selector_all('[class*="glass rounded-2xl"]')
        # Check for duplicates by extracting nicknames
        nicks = []
        for card in cards:
            text = card.inner_text()[:30]
            nicks.append(text)
        unique = len(set(nicks))
        print(f"  Scroll {i+1}: {len(cards)} cards, {unique} unique")

    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_scroll.png")
    print("Screenshot saved")
    browser.close()
