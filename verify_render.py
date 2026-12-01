import sys
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:3000", wait_until="domcontentloaded", timeout=15000)
    pg.wait_for_timeout(4000)
    root_len = pg.evaluate('document.getElementById("root").innerHTML.length')
    print(f"Root HTML length: {root_len}")
    print(f"JS errors: {errs if errs else 'none'}")
    pg.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_recover.png")
    b.close()
