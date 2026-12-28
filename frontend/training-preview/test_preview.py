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
      if(cancel) {
        const target=el
        el.dispatchEvent(new TouchEvent('touchmove',{bubbles:true,cancelable:true,
          touches:[new Touch({target,identifier:1,clientX:185+dx,clientY:300+dy})]}))
      }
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
        assert p.inner_text('#pauseAll')=='开始计时'
        p.wait_for_timeout(1200)
        assert p.inner_text('#elapsed')=='00:00:00'
        def check_groups(completed):
            assert p.locator('.steps .warmStage').all_text_contents()==[
                ('✓ ' if i<=completed else '')+'热身'+str(i) for i in (1,2)]
            assert p.locator('.steps button[data-set]').count()==3
            assert '正式 ×' not in p.inner_text('.session')
            for item in p.locator('.steps button').all():
                assert item.is_visible() and item.evaluate('(e)=>e.scrollWidth<=e.clientWidth')
        check_groups(0)
        p.click('#pauseAll')
        for i in [1,2]:
            assert str(i)+' / 2' in p.inner_text('.session .tag')
            assert p.inner_text('#mark')=='完成一组'
            p.click('#mark')
            check_groups(i)
            assert p.evaluate('!end && !paused && !record().counts["0-1"] && !isDone(rowsNow[1])')
        assert not p.locator('.warming').count()
        p.click('#run')
        deadline=p.evaluate('end')
        p.click('#right')
        p.click('#left')
        assert p.evaluate('end')==deadline
        p.wait_for_function("document.querySelector('#elapsed').textContent !== '00:00:00'", timeout=3500)
        p.click('#pauseAll')
        frozen=p.inner_text('#elapsed')
        rest=p.inner_text('#clock')
        p.wait_for_timeout(1150)
        assert frozen==p.inner_text('#elapsed') and rest!=p.inner_text('#clock')
        p.click('#reset')
        assert p.inner_text('#clock')=='01:00'
        p.click('#pauseAll')
        p.click('#run')
        rest_end=p.evaluate('end')
        swipe(p,-95,100)
        swipe(p,-28)
        swipe(p,-100,selector='#mark')
        swipe(p,-100,cancel=True)
        assert p.evaluate('pos===1')
        p.wait_for_timeout(300)
        assert not p.locator('.neighbor').count()
        swipe(p,-110)
        assert p.locator('.neighbor').count()==1
        assert p.evaluate('end')==rest_end
        p.evaluate("document.querySelector('#mark').dispatchEvent(new MouseEvent('click',{detail:1,bubbles:true}))")
        assert p.evaluate('!record().counts[rowsNow[pos].id]')
        assert p.evaluate('pos===2 && !isDone(rowsNow[1])')
        swipe(p,110)
        assert not p.locator('#body > .session .warming').count()
        assert p.evaluate('end')==rest_end
        p.wait_for_timeout(400)
        assert not p.locator('.neighbor').count()
        p.click('#mark')
        check_groups(2)
        assert p.inner_text('[data-set="1"]')=='✓ 1 组'
        p.set_viewport_size({'width':320,'height':700})
        check_groups(2)
        p.set_viewport_size({'width':390,'height':844})
        p.click('#list')
        p.click('[data-open="1"]')
        assert not p.locator('.warming').count()
        assert p.evaluate('record().counts["0-1"]===1')
        stored=p.evaluate('JSON.parse(localStorage.getItem("yf-progress-"+c.version))[iso(n)]')
        assert stored=={'counts':{'0-1':1},'done':{},'pos':1},stored
        p.click('[data-set="2"]')
        assert p.evaluate('record().counts["0-1"]===2')
        p.click('[data-set="2"]')
        assert p.evaluate('record().counts["0-1"]===1 && record().done["0-1"]===false')
        p.reload()
        p.click('#train')
        assert not p.locator('.warming').count()
        p.click('#pauseAll')
        assert p.evaluate('pos===1 && record().counts["0-1"]===1')
        p.click('[data-set="1"]')
        assert not p.locator('.warming, .doneWarm').count()
        assert p.evaluate('record().counts["0-1"]===0')
        p.click('#mark')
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
