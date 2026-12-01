from playwright.sync_api import sync_playwright
import sys

sys.stdout.reconfigure(encoding='utf-8')

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 800})

    # Collect console messages and errors
    console_msgs = []
    page_errors = []
    page.on("console", lambda msg: console_msgs.append(f"[{msg.type}] {msg.text}"))
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    print("Navigating to http://127.0.0.1:3000 ...")
    page.goto("http://127.0.0.1:3000", wait_until="networkidle", timeout=30000)

    # Wait a bit for React to render
    page.wait_for_timeout(3000)

    # Take screenshot
    page.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\screenshot.png", full_page=True)
    print("Screenshot saved to screenshot.png")

    # Get page content
    title = page.title()
    print(f"Title: {title}")

    # Check if root has content
    root_html = page.inner_html("#root")
    print(f"Root HTML length: {len(root_html)} chars")
    if len(root_html) < 10:
        print("ROOT IS EMPTY - React failed to render!")
    else:
        print(f"Root preview: {root_html[:300]}")

    # Print console messages
    print(f"\n=== Console messages ({len(console_msgs)}) ===")
    for msg in console_msgs[-20:]:
        print(f"  {msg}")

    # Print page errors
    print(f"\n=== Page errors ({len(page_errors)}) ===")
    for err in page_errors:
        print(f"  {err}")

    browser.close()
