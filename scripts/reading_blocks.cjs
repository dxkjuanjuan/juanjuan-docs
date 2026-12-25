// Read static teaching text in isolation. Scripts, popups and network access stay off.
'use strict'
const fs = require('node:fs')
const { chromium } = require('playwright')

function bodyBlocks() {
  const blocks = []
  const selector = 'h1,h2,h3,h4,h5,h6,summary,p,li,pre,td,th,dd,dt,blockquote,[data-step] .snippet > code'
  const ignored = 'aside,nav,footer,dialog,figcaption,form,template,script,style,svg,[hidden],[data-answer]'
  function visible(el) {
    let box=el
    while (box && getComputedStyle(box).display==='contents') box=box.parentElement
    return box && box.checkVisibility({opacityProperty:true,visibilityProperty:true})
  }
  const walker = document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT)
  let last = null
  while (walker.nextNode()) {
    const node = walker.currentNode
    if (node.nodeType===Node.ELEMENT_NODE) {
      if (node.tagName==='BR') last=null
      continue
    }
    const el = node.parentElement
    const block = el?.closest(selector) || el?.closest('small')
    if (!block || el.closest(ignored) || !visible(el)) continue
    // Only the visible reading paragraphs in reviewed frame markup are prose.
    const figure = el.closest('figure')
    if (figure && (figure.parentElement?.closest('figure') ||
        !block.matches('figure.jj-frame[data-focus] > p:is([data-look],[data-readout])'))) continue
    const isQuestion = block.tagName==='SUMMARY'
    if (el.closest('details') && !isQuestion) continue
    const css = getComputedStyle(el)
    if (parseFloat(css.fontSize)<1 || /rgba\(.+,\s*0\)$/.test(css.color)) continue
    const range = document.createRange()
    range.selectNodeContents(node)
    const rects = Array.from(range.getClientRects()).filter(r => r.width > 0 && r.height > 0)
    if (!rects.length) continue
    let clipped = rects.some(r => r.left < -2 || r.top < -2)
    let scrollRight = innerWidth
    for (let parent=el; parent && !clipped; parent=parent.parentElement) {
      const style=getComputedStyle(parent)
      if (style.clipPath!=='none' || style.clip!=='auto') { clipped=true; break }
      if (style.display==='contents' || style.display==='inline') continue
      if (['scroll','auto'].includes(style.overflowX) && parent.scrollWidth > parent.clientWidth) {
        scrollRight=Math.max(scrollRight,parent.getBoundingClientRect().left+parent.scrollWidth)
      }
      const limited = v => v==='hidden'||v==='clip'
      if (!limited(style.overflowX)&&!limited(style.overflowY)) continue
      const box=parent.getBoundingClientRect()
      clipped=rects.some(r =>
        (limited(style.overflowY)&&(r.top<box.top-2||r.bottom>box.bottom+2))||
        (limited(style.overflowX)&&(r.left<box.left-2||r.right>box.right+2)))
    }
    if (clipped || rects.some(r=>r.right>scrollRight+2)) { last=null; continue }
    const exact=/^(pre|pre-line|pre-wrap|break-spaces)$/.test(css.whiteSpace)
    const lines=exact ? node.textContent.split(/\r\n?|\n/) : [node.textContent]
    for(const [i,line] of lines.entries()){
      if (block !== last || i>0) {
        blocks.push([/^H[1-6]$/.test(block.tagName) ? Number(block.tagName[1]) : isQuestion ? 99 : 0, ''])
        last=block
      }
      blocks[blocks.length-1][1]+=line
    }
  }
  return blocks.filter(([,s])=>s.trim())
}

async function read() {
  const html = fs.readFileSync(0,'utf8')
  const browser = await chromium.launch({executablePath:process.argv[2],headless:true,chromiumSandbox:true})
  try {
    const ctx = await browser.newContext({javaScriptEnabled:false,offline:true,serviceWorkers:'block',acceptDownloads:false})
    await ctx.route('**/*', r=>r.abort())
    const page = await ctx.newPage()
    const policy = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; form-action \'none\'; base-uri \'none\'">'
    await page.setContent('<!doctype html>'+policy+html,{timeout:45000})
    const pages=[]
    for(const width of [360,768,1024,1440]) {
      await page.setViewportSize({width,height:820})
      pages.push({width,blocks:await page.evaluate(bodyBlocks)})
    }
    return pages
  } finally { await browser.close() }
}

read().then(pages=>process.stdout.write(JSON.stringify(pages)))
  .catch(()=>{ process.exitCode=2 })
