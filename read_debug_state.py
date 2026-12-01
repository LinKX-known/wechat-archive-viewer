import sys
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    pg.goto("http://127.0.0.1:3000", wait_until="domcontentloaded", timeout=15000)
    pg.wait_for_timeout(2000)
    for t in pg.query_selector_all("button"):
        if "朋友圈" in t.inner_text():
            t.click(); break

    def state(label):
        try:
            txt = pg.query_selector("#mfeed-debug").inner_text()
        except Exception:
            txt = "<no debug el>"
        print(f"{label}: {txt}")

    pg.wait_for_timeout(10000)
    state("初始")

    for el in pg.query_selector_all("button"):
        try:
            if "张瑜倩" in el.inner_text():
                el.click()
                break
        except Exception:
            pass
    pg.wait_for_timeout(1500); state("点击后1.5s")
    pg.wait_for_timeout(5000); state("点击后6.5s")
    pg.wait_for_timeout(8000); state("点击后14.5s")

    b.close()
