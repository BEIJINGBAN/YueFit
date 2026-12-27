from threading import Thread
from playwright.sync_api import sync_playwright
from preview import page, server, ROOT


def swipe(p, dx, dy=0, selector='#body', cancel=False):
    p.evaluate("""([dx,dy,selector,cancel])=>{
      const el=document.querySelector(selector)
      const send=(name,x,y)=>el.dispatchEvent(new TouchEvent(name,{
        bubbles:true,cancelable:true,
        [name==='touchstart'?'touches':'changedTouches']:
        [new Touch({target:el,identifier:1,clientX:x,clientY:y})]}))
      send('touchstart',185,300)
      send(cancel?'touchcancel':'touchend',185+dx,300+dy)
    }""", [dx,dy,selector,cancel])


def test():
    prod = page(production=True)
    original = (ROOT/'web/index.html').read_text(encoding='utf8')
    for fragment in ("navigator.serviceWorker.register('/sw.js')","fetch('/api/'","api('admin/login'", "api('plan','PUT'"):
        assert fragment in prod, fragment
    assert prod.count('localStorage') == original.count('localStorage')
    assert 'navigator.serviceWorker.register' not in page(production=False)
    with server(0) as http, sync_playwright() as pw:
        Thread(target=http.serve_forever,daemon=True).start()
        browser = pw.chromium.launch(channel='chrome')
        p = browser.new_page(viewport={'width':390,'height':844},has_touch=True)
        p.set_default_timeout(4000)
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.goto('http://127.0.0.1:%d/' % http.server_port)
        p.wait_for_selector('[data-open="1"]')
        swipe(p,-100)
        assert p.evaluate('n===today()+1')
        swipe(p,100)
        assert p.evaluate('n===today()')
        p.wait_for_timeout(400)
        p.click('[data-open="1"]')
        assert p.locator('#warmGroup').count()==1
        p.click('#warmGroup')
        p.click('#warmGroup')
        assert p.get_attribute('#warmGroup','aria-pressed')=='false'
        p.click('#warmGroup')
        assert p.evaluate('!record().counts["0-1"] && !isDone(rowsNow[1])')
        p.click('#run')
        p.wait_for_function("document.querySelector('#elapsed').textContent !== '全程 00:00:00'", timeout=3500)
        p.click('#pauseAll')
        frozen=p.inner_text('#elapsed')
        rest=p.inner_text('#clock')
        p.wait_for_timeout(1150)
        assert frozen==p.inner_text('#elapsed') and rest!=p.inner_text('#clock')
        p.click('#reset')
        assert p.inner_text('#clock')=='01:00'
        p.click('#pauseAll')
        swipe(p,-95,100)
        swipe(p,-28)
        swipe(p,-100,selector='#mark')
        swipe(p,-100,cancel=True)
        assert p.evaluate('pos===1')
        swipe(p,-110)
        p.evaluate("document.querySelector('#mark').dispatchEvent(new MouseEvent('click',{detail:1,bubbles:true}))")
        assert p.evaluate('!record().counts[rowsNow[pos].id]')
        assert p.evaluate('pos===2 && !isDone(rowsNow[1])')
        swipe(p,110)
        assert p.get_attribute('#warmGroup','aria-pressed')=='true'
        p.wait_for_timeout(400)
        p.click('#mark')
        p.click('#list')
        p.click('[data-open="1"]')
        assert p.get_attribute('#warmGroup','aria-pressed')=='true'
        assert p.evaluate('record().counts["0-1"]===1')
        stored=p.evaluate('JSON.parse(localStorage.getItem("yf-progress-"+c.version))[iso(n)]')
        assert stored=={'counts':{'0-1':1},'done':{},'pos':1},stored
        p.reload()
        p.click('#train')
        assert p.get_attribute('#warmGroup','aria-pressed')=='false'
        assert p.evaluate('pos===1 && record().counts["0-1"]===1')
        p.click('#mark')
        p.click('#mark')
        assert p.evaluate('pos===2 && isDone(rowsNow[1])')
        p.click('[data-jump="0"]')
        swipe(p,100)
        assert p.evaluate('pos===0 && !isDone(rowsNow[0])')
        p.click('#list')
        p.wait_for_timeout(400)
        for index in [0,2,3,4,5,6,7]:
            p.click('[data-check="%d"]' % index)
        assert '训练已结束' in p.inner_text('#workbar')
        stopped=p.inner_text('#elapsed')
        p.wait_for_timeout(1100)
        assert p.inner_text('#elapsed')==stopped
        assert not errors,errors
        browser.close()
        http.shutdown()


if __name__=='__main__':
    test()
    print('training preview OK')
