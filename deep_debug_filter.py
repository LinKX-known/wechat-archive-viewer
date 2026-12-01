import sys, json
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
    pg.wait_for_timeout(9000)

    for el in pg.query_selector_all("button"):
        try:
            if "张瑜倩" in el.inner_text():
                el.click(); break
        except Exception:
            pass
    pg.wait_for_timeout(12000)

    # 页面内直接请求 count，看响应体
    body = pg.evaluate("""async () => {
        const r = await fetch('/api/moments/count?username=wxid_dgcwvqv9jbxe19');
        return await r.text();
    }""")
    print("count 响应体:", body)

    body2 = pg.evaluate("""async () => {
        const r = await fetch('/api/moments?limit=100&offset=0&username=wxid_dgcwvqv9jbxe19');
        const j = await r.json();
        return JSON.stringify({n: j.length, first: j[0] ? j[0].user_name : null});
    }""")
    print("moments 响应:", body2)

    # 当前 DOM 状态
    cards = pg.query_selector_all('[class*="glass rounded-2xl"]')
    print(f"渲染卡片数: {len(cards)}")
    try:
        print("顶部:", pg.query_selector(".sticky").inner_text().replace("\n", " | "))
    except Exception:
        print("顶部: 无")
    empty = pg.query_selector("text=暂无朋友圈数据")
    print("显示'暂无朋友圈数据':", bool(empty))

    b.close()
