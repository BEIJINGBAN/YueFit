// V7 keeps exclusive ownership of progress and rest timing.
;(() => {
  const render = draw
  const bar = document.createElement('div')
  bar.id = 'workbar'
  $('body').before(bar)
  const warm = new Set()
  let version, date, started = null, accumulated = 0, finished = false

  function elapsed() {
    return accumulated + (started === null ? 0 : Math.max(0, Date.now() - started))
  }
  function pause() {
    accumulated = elapsed()
    started = null
  }
  function tick() {
    const output = $('elapsed')
    if (!output) return
    const seconds = Math.floor(elapsed() / 1000)
    output.textContent = '全程 ' + [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
      .map(v => String(v).padStart(2, '0')).join(':')
  }
  setInterval(tick, 500)
  let begun = false
  function showTime() {
    bar.replaceChildren()
    if (n !== today() || phase(n,c) % 2) return
    const complete = rowsNow.every(isDone)
    if (complete && !finished) pause()
    if (!complete && training && (!begun || finished)) {
      begun = true
      started = Date.now()
    }
    finished = complete
    if (!begun) return
    bar.innerHTML = '<b id="elapsed"></b>' + (complete ? '训练已结束' :
      '<button id="pauseAll">' + (started === null ? '继续全程' : '暂停全程') + '</button>')
    tick()
  }
  bar.onclick = e => {
    if (e.target.id !== 'pauseAll') return
    if (started === null) started = Date.now()
    else pause()
    showTime()
  }
  function showWarmup() {
    const r = rowsNow[pos]
    const info = $('body').querySelector('.warmup')
    if (!info || !r.enabled || !r.warm.length) return
    const b = document.createElement('button')
    b.id = 'warmGroup'
    function update() {
      const checked = warm.has(r.id)
      b.setAttribute('aria-pressed', String(checked))
      b.textContent = checked ? '✓ 热身 1 / 1 组 · 撤销' : '完成热身 · 0 / 1 组'
    }
    b.onclick = e => {
      e.stopPropagation()
      if (warm.has(r.id)) warm.delete(r.id)
      else warm.add(r.id)
      update()
    }
    update()
    info.after(b)
  }
  draw = function() {
    render()
    if (!c) return
    if (version !== c.version || date !== today()) {
      version = c.version
      date = today()
      warm.clear()
      started = null
      accumulated = 0
      begun = finished = false
    }
    showTime()
    if (training) showWarmup()
  }

  const area = $('body')
  let start, blockUntil = 0
  area.addEventListener('touchstart', e => {
    const t = e.touches[0]
    start = e.touches.length === 1 && !e.target.closest('input,select,button,a,textarea') &&
      t.clientX > 24 && t.clientX < innerWidth - 24 ? [t.clientX, t.clientY] : null
  }, {passive:true})
  area.addEventListener('touchcancel', () => { start = null })
  area.addEventListener('touchmove', e => {
    if (start && (e.touches.length !== 1 || Math.abs(e.touches[0].clientY - start[1]) > 42)) start = null
  }, {passive:true})
  area.addEventListener('touchend', e => {
    if (!start) return
    const [x,y] = start
    start = null
    const t = e.changedTouches[0], dx = t.clientX - x, dy = Math.abs(t.clientY - y)
    if (Math.abs(dx) < 65 || dy > 42 || Math.abs(dx) < 2 * dy) return
    if (e.cancelable) e.preventDefault()
    blockUntil = performance.now() + 350
    const dir = dx < 0 ? 1 : -1
    if (training) pos = Math.max(0, Math.min(rowsNow.length - 1, pos + dir))
    else n += dir
    draw()
    window.scrollTo(0, 0)
  }, {passive:false})
  area.addEventListener('click', e => {
    if (performance.now() < blockUntil && e.detail) {
      e.stopImmediatePropagation()
      e.preventDefault()
    }
  }, true)
})()
