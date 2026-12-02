# Kehai, r2.1 audit: click-select vs marquee-select on a brush V, then Delete.
import asyncio, sys, os, json
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1400,'height':900})
        await pg.goto("file://"+os.path.abspath(sys.argv[1])); await pg.wait_for_timeout(2500)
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
        status = lambda: pg.evaluate("document.body.innerText.split('\\n').slice(-3).join(' | ')")
        await pg.keyboard.press("v")
        out = {}
        for dx,dy,name in [(80,100,'on-line'),(81,101,'on-line+1'),(160,200,'corner')]:
            await pg.mouse.click(x0+dx, y0+dy); await pg.wait_for_timeout(400)
            out[name] = await status()
        await pg.screenshot(path="audit/r22/click-select.png")
        # marquee
        await pg.mouse.move(x0-30,y0-30); await pg.mouse.down(); await pg.mouse.move(x0+170,y0+110,steps=10); await pg.mouse.move(x0+350,y0+240,steps=10); await pg.mouse.up(); await pg.wait_for_timeout(600)
        out['marquee'] = await status()
        await pg.screenshot(path="audit/r22/marquee.png")
        await pg.keyboard.press("Delete"); await pg.wait_for_timeout(1500)
        out['after-delete'] = await status()
        await pg.screenshot(path="audit/r22/marquee-delete.png")
        print(json.dumps(out, indent=1)); await b.close()
asyncio.run(main())
