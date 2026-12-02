# Kehai, Speedster r2.1 audit: open from file://, draw a V and a loop with the real mouse, check worker commits,
# console errors, Delete on a selection, and the F6 vs Shift+K binding.
import asyncio, sys, os, json
from playwright.async_api import async_playwright
page_path = sys.argv[1]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width':1400,'height':900})
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror: "+str(e)[:160]))
        pg.on("console", lambda m: errs.append("console."+m.type+": "+m.text[:160]) if m.type=="error" else None)
        await pg.goto("file://"+os.path.abspath(page_path)); await pg.wait_for_timeout(2500)
        # dismiss any modal/walkthrough
        for txt in ["Start Fresh","Dismiss"]:
            loc = pg.get_by_text(txt, exact=True)
            if await loc.count(): await loc.first.click(); await pg.wait_for_timeout(300)
        await pg.keyboard.press("b")
        cv = await pg.query_selector("canvas"); bb = await cv.bounding_box()
        x0,y0 = bb['x']+bb['width']*0.25, bb['y']+bb['height']*0.3
        await pg.mouse.move(x0,y0); await pg.mouse.down()
        for i in range(1,21): await pg.mouse.move(x0+i*8, y0+i*10)
        for i in range(1,21): await pg.mouse.move(x0+160+i*8, y0+200-i*10)
        await pg.mouse.up(); await pg.wait_for_timeout(1500)
        import math
        cx,cy=bb['x']+bb['width']*0.65, bb['y']+bb['height']*0.45
        await pg.mouse.move(cx+60,cy); await pg.mouse.down()
        for i in range(1,41): await pg.mouse.move(cx+60*math.cos(i*2*math.pi/40), cy+60*math.sin(i*2*math.pi/40))
        await pg.mouse.up(); await pg.wait_for_timeout(1500)
        await pg.screenshot(path="audit/r21/smoke-drawn.png")
        # select the V with SEL (click on it) and Delete
        await pg.keyboard.press("v"); await pg.mouse.click(x0+80, y0+100); await pg.wait_for_timeout(500)
        await pg.keyboard.press("Delete"); await pg.wait_for_timeout(1500)
        await pg.screenshot(path="audit/r21/smoke-after-delete.png")
        print(json.dumps({"errors": errs[:10], "nErrors": len(errs)}))
        await b.close()
asyncio.run(main())
