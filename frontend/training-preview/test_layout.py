"""Viewport tap tests. No locator auto-scroll before measuring the main action."""
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
from preview import server


def center(p, selector):
    return p.eval_on_selector(selector, """e=>{
      const b=e.getBoundingClientRect(), x=b.x+b.width/2,y=b.y+b.height/2
      return [x,y,document.elementFromPoint(x,y)?.closest('button')?.id,b.bottom]
    }""")


def run():
    out=Path(__file__).parent/'screenshots'
    out.mkdir(exist_ok=True)
    with server(0) as http, sync_playwright() as pw:
        Thread(target=http.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel='chrome')
        try:
            for w,h in [(320,568),(375,667),(390,844),(430,932)]:
                p=browser.new_page(viewport={'width':w,'height':h},has_touch=True)
                p.goto('http://127.0.0.1:%d/'%http.server_port)
                p.click('[data-open="1"]')
                print(w,center(p,'#mark'))
                assert p.locator('.steps .warmStage').count()==2
                x,y,hit,bottom=center(p,'#mark')
                assert hit=='mark' and bottom<=h
                assert p.evaluate('scrollY===0')
                p.tap('[data-set="3"]',force=True,timeout=2000)
                assert p.evaluate('pos===1 && !record().counts["0-1"]')
                for i in range(4):
                    assert center(p,'#mark')[:3]==[x,y,'mark']
                    assert p.evaluate("""new Set([...document.querySelectorAll('.steps > *')]
                      .map(el=>el.offsetTop)).size===1 && document.body.scrollWidth<=innerWidth""")
                    if i in (1,3):
                        phase='warm' if i==1 else 'formal'
                        p.screenshot(path=out/f'{w}-{phase}.png')
                    p.touchscreen.tap(x,y)
                    assert p.evaluate('training && pos===1 && !end && !paused')
                assert p.evaluate('record().counts["0-1"]===2')
                # Force overflow even on tall screens without altering plan data.
                p.evaluate("""()=>{
                  const spacer=document.createElement('p')
                  spacer.style.height='100vh'
                  document.querySelector('.session article').append(spacer)
                  document.querySelector('.trainingViewport').scrollTop=9999
                }""")
                assert p.evaluate('document.querySelector(".trainingViewport").scrollTop>0')
                assert p.locator('#elapsed').bounding_box()['y']>=0
                for selector in ['#run','#reset','#list','#pauseAll']:
                    assert center(p,selector)[2]==selector[1:],selector
                for selector in ['#run','#reset','#pauseAll','#list']:
                    x,y,_,_=center(p,selector)
                    p.touchscreen.tap(x,y)
                    if selector=='#run':
                        assert p.evaluate('end>Date.now()')
                    if selector=='#reset':
                        assert p.evaluate('!end && !paused')
                    if selector=='#pauseAll':
                        assert p.inner_text('#pauseAll')=='暂停计时'
                assert p.evaluate('!training')
                p.close()
        finally:
            browser.close()
            http.shutdown()


if __name__=='__main__':
    run()
