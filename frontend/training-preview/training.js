// Keep all new state in memory.
;(() => {
  const area = $('body'), render = draw, warm = new Map()
  const formal = new Set()
  // A separate scroll region keeps the fixed exit clear of every control.
  const viewport = document.createElement('div')
  viewport.className = 'trainingViewport'
  area.before(viewport)
  viewport.append(area)
  const bar = document.createElement('div')
  bar.id = 'workbar'
  viewport.before(bar)
  let key, started = null, total = 0, begun = false
  function pause() {
    if (started !== null) total += Math.max(0, Date.now() - started)
    started = null
  }
  function tick() {
    if (!$('elapsed')) return
    const s = Math.floor((total + (started === null ? 0 : Math.max(0,Date.now()-started))) / 1000)
    $('elapsed').textContent = [Math.floor(s/3600), Math.floor(s/60)%60,s%60]
      .map(x => String(x).padStart(2,'0')).join(':')
  }
  setInterval(tick,250)
  function showTime() {
    bar.replaceChildren()
    if (n !== today() || phase(n,c)%2 || (!training && !begun)) return
    const complete = rowsNow.every(isDone)
    if (complete) pause()
    bar.innerHTML = '<div><small>全程训练</small><b id="elapsed"></b></div>' +
      (complete ? '训练已结束' : '<button id="pauseAll">' +
      (!begun ? '开始计时' : started === null ? '继续计时' : '暂停计时') + '</button>')
    tick()
  }
  bar.onclick = e => {
    if (e.target.id !== 'pauseAll') return
    begun = true
    if (started === null) started = Date.now()
    else pause()
    showTime()
  }
  function warming(r) {
    return r.enabled && !formal.has(r.id) && !isDone(r) && !record().counts[r.id] && (warm.get(r.id)||0) < r.warm?.length
  }
  function decorate(root,r) {
    const info = root.querySelector('.warmup')
    if (!info || !r.warm?.length) return
    const index = warm.get(r.id)||0, part = r.warm[index]
    const active = warming(r)
    const stages = root.querySelector('.steps') || document.createElement('div')
    if (!stages.parentNode) {
      stages.className = 'steps'
      info.after(stages)
    }
    const buttons = stages.querySelectorAll('[data-set]')
    const next = (record().counts[r.id] || 0) + 1
    buttons.forEach(b => {
      b.disabled = active
      if (!active && !isDone(r) && +b.dataset.set === next) b.setAttribute('aria-current','step')
    })
    const fragment = document.createDocumentFragment()
    r.warm.forEach((w,i) => {
      const stage = document.createElement('button')
      stage.disabled = true
      stage.className = 'warmStage'
      stage.textContent = (i < index ? '✓ ' : '') + '热身' + (i+1)
      stage.title = warmText({warm:[w]})
      if (i < index) stage.classList.add('doneWarm')
      if (active && i === index) stage.setAttribute('aria-current','step')
      fragment.append(stage)
    })
    stages.prepend(fragment)
    info.remove()
    const hint = root.querySelector('.stepHint')
    if (hint && !r.side) hint.remove()
    else if (hint) hint.textContent = '两侧练完记一组'
    const card = root.querySelector('article'), big = card.querySelector('.big')
    if (!active) {
      if (!isDone(r)) card.querySelector('.tag').textContent = '正式组'
      return
    }
    card.classList.add('warming')
    card.querySelector('.tag').textContent = '热身  ' + (index+1) + ' / ' + r.warm.length
    big.innerHTML = '<span class="load">' + esc(part.load) + '</span> × ' + esc(fmt(part.count)) +
      '<small> 次' + (part.side ? '/侧' : '') + '</small>'
    root.querySelector('#mark').textContent = '完成一组'
  }
  draw = function() {
    render()
    if (!c) return
    const next = c.version + ':' + today()
    if (key !== next) {
      key = next
      warm.clear()
      formal.clear()
      started = null
      total = 0
      begun = false
    }
    showTime()
    document.querySelector('main').classList.toggle('inTraining',training)
    if (training) {
      const r = rowsNow[pos]
      if (record().counts[r.id] || isDone(r)) formal.add(r.id)
      decorate(area,r)
    }
  }
  let drag, ghost, blockUntil = 0
  area.addEventListener('click', e => {
    if (performance.now() < blockUntil && e.detail) {
      e.stopImmediatePropagation()
      e.preventDefault()
    } else if (training && e.target.closest('[data-set]') && warming(rowsNow[pos])) {
      e.stopImmediatePropagation()
    } else if (training && e.target.closest('#mark') && warming(rowsNow[pos])) {
      e.stopImmediatePropagation()
      const id = rowsNow[pos].id
      warm.set(id,(warm.get(id)||0)+1)
      draw()
    }
  },true)

  const translate = x => 'translate3d('+x+'px,0,0)'
  function makeInert(node) {
    node.inert = true
    node.className = 'neighbor'
    node.querySelectorAll('[id]').forEach(el => {
      el.classList.add('copy-'+el.id)
      el.removeAttribute('id')
    })
  }
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  function clearGhost() {
    ghost?.remove()
    ghost = null
  }
  function move(dx) {
    const dir = dx < 0 ? 1 : -1
    if (dir !== drag.dir) {
      clearGhost()
      drag.dir = dir
      if (!training || rowsNow[pos+dir]) {
        ghost = document.createElement('div')
        if (training) {
          ghost.innerHTML = sessionHTML(pos+dir)
          decorate(ghost,rowsNow[pos+dir])
          ghost.querySelector('#clock').textContent = $('clock').textContent
        } else {
          const day = n+dir, p = phase(day,c)
          ghost.innerHTML = listHTML(Math.ceil(p/2)%3,p%2,day===today() && !(p%2))
        }
        makeInert(ghost)
        ghost.style.transform = translate(dir*drag.width)
        area.append(ghost)
      }
    }
    drag.dx = ghost ? Math.sign(dx)*Math.min(Math.abs(dx),drag.width) : dx/(3+Math.abs(dx)/60)
    if (!reduced.matches) area.style.transform = translate(drag.dx)
  }
  area.addEventListener('touchstart', e => {
    if (drag) release(false)
    const t = e.touches[0]
    if (e.touches.length!==1 || e.target.closest('input,select,button:not(.entry),a,textarea') ||
        t.clientX<22 || t.clientX>innerWidth-22) return
    area.getAnimations().forEach(a=>a.cancel())
    area.querySelectorAll('.neighbor').forEach(node=>node.remove())
    drag = {x:t.clientX, y:t.clientY, last:t.clientX, time:e.timeStamp, width:area.clientWidth+16}
  },{passive:true})
  area.addEventListener('touchmove', e => {
    if (!drag) return
    const t = e.touches[0], dx = t.clientX-drag.x, dy = Math.abs(t.clientY-drag.y)
    if (e.touches.length!==1 || (!drag.dir && dy>8 && dy>Math.abs(dx))) return release(false)
    if (!drag.dir && Math.abs(dx)<Math.max(8,dy*1.4)) return
    if (e.cancelable) e.preventDefault()
    if (e.timeStamp-drag.time>65) {
      drag.previous = drag.last
      drag.previousTime = drag.time
      drag.time = e.timeStamp
      drag.last = t.clientX
    }
    move(dx)
  },{passive:false})
  function release(commit) {
    const d = drag
    drag = null
    if (!d?.dir) return
    blockUntil = performance.now()+260
    const offset = d.dx + (commit ? d.dir*d.width : 0)
    area.style.transform = ''
    if (commit) {
      clearGhost()
      const outgoing = document.createElement('div')
      outgoing.append(...area.childNodes)
      makeInert(outgoing)
      if (training) pos += d.dir
      else n += d.dir
      draw()
      if (!reduced.matches) {
        ghost = outgoing
        ghost.style.transform = translate(-d.dir*d.width)
        area.append(ghost)
      }
    }
    if (reduced.matches) return clearGhost()
    const old = ghost
    ghost = null
    const anim = area.animate([{transform:translate(offset)},{transform:translate(0)}],
      {duration:commit?260:220,easing:'cubic-bezier(.2,.78,.24,1)'})
    anim.onfinish = anim.oncancel = () => old?.remove()
  }
  area.addEventListener('touchcancel',()=>release(false))
  area.addEventListener('touchend', e => {
    if (!drag) return
    const t = e.changedTouches[0], dx = t.clientX-drag.x, dy = Math.abs(t.clientY-drag.y)
    if (!drag.dir && (Math.abs(dx)<24 || Math.abs(dx)<dy*1.5)) return release(false)
    if (e.cancelable) e.preventDefault()
    move(dx)
    const dt = e.timeStamp-(drag.previousTime??drag.time)
    const speed = dt>=12 && dt<150 ? (t.clientX-(drag.previous??drag.last))/dt : 0
    release(!!ghost && Math.abs(dx)>dy*1.5 &&
      (Math.abs(dx)>drag.width*.23 || (Math.abs(dx)>45 && speed*drag.dir<-.5)))
  },{passive:false})
})()
