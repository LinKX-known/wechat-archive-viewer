import sys
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:3000", wait_until="domcontentloaded", timeout=15000)
    pg.wait_for_timeout(2000)
    for tab in pg.query_selector_all("button"):
        if "朋友圈" in tab.inner_text():
            tab.click()
            break
    pg.wait_for_timeout(6000)
    pg.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_months.png")
    print(f"JS errors: {errs if errs else 'none'}")

    # Select a month via the dropdown
    sel = pg.query_selector("select")
    if sel:
        opts = sel.eval_on_selector_all("option", "els => els.map(e => e.value)")
        print(f"Month options available: {len(opts)} (first 3: {opts[:3]})")
        if "2026-05" in opts:
            sel.select_option("2026-05")
            pg.wait_for_timeout(4000)
            pg.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_may.png")
            print("Selected 2026-05 and captured ss_may.png")
    b.close()
