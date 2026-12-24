/* One viewer per document, no external dependencies. Place after the last figure. */
;(() => {
  'use strict'
  const items = [...document.querySelectorAll('.jj-frame[data-focus]')]
  if (!items.length || document.querySelector('dialog.jj-zoom') ||
      typeof HTMLDialogElement === 'undefined' || !HTMLDialogElement.prototype.showModal) return
  const viewer = document.createElement('dialog')
  viewer.className = 'jj-zoom'
  viewer.setAttribute('aria-label', '完整原图，橙框对应正文选区')
  viewer.innerHTML = '<div class="jj-top"><b></b><div class="jj-controls">' +
    '<button type="button" data-fit>看全图</button><button type="button" data-region>回到局部</button>' +
    '<button type="button" data-grow>放大</button><button type="button" data-shut autofocus>关闭</button></div></div>' +
    '<div class="jj-pan" tabindex="0" role="region" aria-label="原图，可用方向键或滑动查看">' +
    '<div class="jj-original"><img alt=""><span class="jj-mark" aria-hidden="true"></span></div></div>' +
    '<div class="jj-bottom"><details><summary>读图说明</summary><p></p></details>' +
    '<span role="status"></span>　橙框标出正文位置。滑动或用方向键移图。</div>'
  document.body.append(viewer)
  const find = s => viewer.querySelector(s)
  const pan = find('.jj-pan'), original = find('.jj-original'), img = find('img')
  const close = find('[data-shut]'), grow = find('[data-grow]')
  const help = find('details'), explanation = find('details p')
  let ident = 'jj-frame-description'
  while (document.getElementById(ident)) ident += '-x'
  explanation.id = ident
  img.setAttribute('aria-describedby', ident)
  help.addEventListener('toggle', () => paint(mode))
  let current, mode, scale, center, lastView
  function track() {
    if (!viewer.open || !lastView || pan.clientWidth !== lastView.w || pan.clientHeight !== lastView.h) return
    const left = pan.scrollLeft, top = pan.scrollTop
    if (Math.abs(left-lastView.left)<1 && Math.abs(top-lastView.top)<1) return
    if (Math.abs(left-lastView.left)>=1) center.x = (left + pan.clientWidth/2) / original.offsetWidth
    if (Math.abs(top-lastView.top)>=1) center.y = (top + pan.clientHeight/2) / original.offsetHeight
    mode = 'stay'
    lastView.left = left
    lastView.top = top
  }
  pan.addEventListener('scroll', track, {passive:true})
  function paint(action) {
    if (!current || !viewer.open) return
    const {x, y, w, h, width, height} = current
    const fit = Math.min(pan.clientWidth / width, pan.clientHeight / height)
    const start = Math.min(2, pan.clientWidth / w * .96, pan.clientHeight / h * .96)
    if (action === 'grow') track()
    if (action === 'region' || action === 'fit') {
      center = {x:(x+w/2)/width, y:(y+h/2)/height}
    }
    if (action === 'fit') scale = Math.min(1, fit)
    if (action === 'region') scale = Math.max(Math.min(fit, 1), start)
    if (action === 'grow') scale = Math.min(6, scale * 1.6)
    mode = action === 'grow' ? 'stay' : action
    const px = Math.max(1, Math.floor(width * scale)), py = Math.max(1, Math.floor(height * scale))
    original.style.width = px + 'px'
    original.style.height = py + 'px'
    pan.scrollLeft = Math.round(px * center.x - pan.clientWidth / 2)
    pan.scrollTop = Math.round(py * center.y - pan.clientHeight / 2)
    lastView = {left:pan.scrollLeft, top:pan.scrollTop, w:pan.clientWidth, h:pan.clientHeight}
    if (scale === 6 && document.activeElement === grow) pan.focus({preventScroll:true})
    grow.disabled = scale === 6
    find('[role=status]').textContent = Math.round(scale * 100) + '%'
  }
  function open(item, button) {
    const [x, y, w, h] = item.dataset.window.split(',').map(Number)
    const src = item.querySelector('.jj-window img')
    const width = Number(src.getAttribute('width')), height = Number(src.getAttribute('height'))
    current = {x, y, w, h, width, height, button}
    find('b').textContent = item.querySelector('figcaption strong').textContent
    help.open = false
    explanation.textContent = item.querySelector('[data-readout]').textContent
    img.alt = src.alt
    img.src = src.src
    Object.assign(find('.jj-mark').style, {left:100*x/width+'%',top:100*y/height+'%',
      width:100*w/width+'%',height:100*h/height+'%'})
    viewer.showModal()
    close.focus({preventScroll:true})
    paint('region')
  }
  close.onclick = () => viewer.close()
  viewer.addEventListener('close', () => {
    if (viewer.open) return
    img.removeAttribute('src')
    if (current?.navigating) {
      // Native dialog.close() may restore the trigger even after the reader navigates.
      if (document.activeElement === current.button || document.activeElement === document.body) {
        let id = location.hash.slice(1)
        try { id = decodeURIComponent(id) } catch { /* Keep the literal ID. */ }
        const dest = document.getElementById(id)
        if (dest) {
          if (!dest.hasAttribute('tabindex') && dest.tabIndex < 0) dest.tabIndex = -1
          dest.focus({preventScroll:true})
        }
      }
    } else if (current?.button.isConnected) current.button.focus({preventScroll:true})
    lastView = null
    current = null
  })
  viewer.addEventListener('click', ev => {
    if (ev.target !== viewer) return
    const r = viewer.getBoundingClientRect()
    if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) viewer.close()
  })
  grow.onclick = () => paint('grow')
  find('[data-fit]').onclick = () => paint('fit')
  find('[data-region]').onclick = () => paint('region')
  viewer.addEventListener('keydown', ev => {
    if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.isComposing || ev.defaultPrevented || help.contains(ev.target)) return
    const dir = {ArrowLeft:[-64,0],ArrowRight:[64,0],ArrowUp:[0,-64],ArrowDown:[0,64]}[ev.key]
    if (dir) {ev.preventDefault(); pan.scrollBy(...dir)}
  })
  window.addEventListener('resize', () => paint(mode))
  // Run before a host reader moves focus to the new chapter.
  window.addEventListener('hashchange', () => {
    if (current) current.navigating = true
    if (viewer.open) viewer.close()
  }, {capture:true})
  for (const item of items) {
    const btn = item.querySelector('[data-open-frame]')
    if (!btn) continue
    btn.hidden = false
    btn.onclick = () => open(item, btn)
  }
})()
