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
    for t in pg.query_selector_all("button"):
        if "朋友圈" in t.inner_text():
            t.click(); break
    pg.wait_for_timeout(11000)

    # 用 JS 精确点击含 "3ino21" 的按钮（晚夜玉衡那个账号）
    res = pg.evaluate("""() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const hit = btns.find(b => b.innerText.includes('3ino21'));
        if (hit) { hit.click(); return hit.innerText.replace(/\\n/g, ' | '); }
        const any = btns.find(b => b.innerText.includes('张瑜倩'));
        if (any) { any.click(); return 'FALLBACK: ' + any.innerText.replace(/\\n/g, ' | '); }
        return 'NOT FOUND';
    }""")
    print("点击:", res)
    pg.wait_for_timeout(14000)

    try:
        print("顶部:", pg.query_selector(".sticky").inner_text().replace("\n", " | "))
    except Exception:
        print("顶部: 无")

    cards = pg.query_selector_all('[class*="glass rounded-2xl"]')
    print(f"渲染卡片数: {len(cards)}")
    pg.screenshot(path=r"C:\Users\c1135\Desktop\WECHAT\ss_missing.png")
    print(f"JS errors: {errs if errs else 'none'}")
    b.close()
