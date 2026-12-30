"""Two follow-ups: the clip difference seen on the studio's real stage, and what Save does when an export fails."""
from playwright.sync_api import sync_playwright
import pathlib,sys
src=pathlib.Path(sys.argv[1]).resolve(); o=pathlib.Path('/tmp/r3a')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    pg=b.new_context(viewport={'width':1280,'height':800},accept_downloads=True).new_page(); pg.goto(src.as_uri()); pg.wait_for_timeout(700)
    dis="document.querySelectorAll('.modal-backdrop').forEach(e=>e.remove())"
    pg.evaluate(dis); pg.set_input_files('input[accept=".json,.html,.htm"]',str(o/'doc.json')); pg.wait_for_timeout(400)
    pg.get_by_role('button',name='Dismiss').click(); pg.evaluate("SpeedsterApp.setCurrentFrame(6)"); pg.wait_for_timeout(300); pg.screenshot(path=str(o/'studio-f7.png'))
    pg.evaluate("SpeedsterApp.getDoc().stageWidth=1000.5"); pg.evaluate("SpeedsterApp.openShareModal()"); pg.wait_for_timeout(200)
    print('panel says:',pg.inner_text('#share-size-val'))
    try:
        with pg.expect_download(timeout=3000) as d: pg.click('#share-save-btn')
        d.value.save_as(o/'failed.html'); print('Save still gave a file of',(o/'failed.html').stat().st_size,'bytes')
    except Exception as e: print('no download',str(e)[:60])
    b.close()
