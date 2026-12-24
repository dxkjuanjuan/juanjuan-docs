// Offline geometry and teaching sequence checks. Does not evaluate the student's answer.
'use strict'
const fs = require('node:fs')
const {createHash} = require('node:crypto')
const hash = data => createHash('sha256').update(data).digest('hex')
const text = s => typeof s === 'string' && s.trim().length > 0

function referenceOK(c) {
  const locator = /§\s*\d|第[一二三四五六七八九十百千零〇至\d.～–-]+[章节条页款]|\b(?:pages?|p\.|section|chapter)\s*\d|(?:条目|小节|章节)\s*[^\s，。、：:]+|(?:图|表)\s*[一二三四五六七八九十百千零〇\d]|(?:附录|appendix)\s*[A-Z\d]/i
  const unverified = /(?:AI|机器|大模型|自动)(?:生成的?|整理的?)?(?:摘要|总结|笔记|纪要|概括)|待核实|有待查证|暂缺|请补充|尚未验证|待确认|待补|TBD\b|TODO\b|^(?:参考资料|资料|网络|网上|教材|课本|AI|网络搜索)[\d号]*$/i
  if (!locator.test(c.locator) || [c.authority,c.locator].some(t=>unverified.test(t.replace(/[\s_·-]/g,'')))) return false
  if (c.url===undefined) return true
  if (!text(c.url) || !/^https?:\/\/[^/]/i.test(c.url) || /[\s\x00-\x1f<>"\\]/.test(c.url)) return false
  try {
    const url=new URL(c.url)
    return !url.username && !url.password && !c.url.split('/')[2].includes('@') && url.port!=='0'
  } catch {return false}
}

function validateCourse(u) {
  const {material:m,transfer:t}=u
  const frames=u.figures.flatMap(f=>f?.frameIds??[])
  if (!u.bridges?.length || !u.concepts?.length || !u.figures.length ||
      u.figures.some(f=>f.frameIds!=null&&(!Array.isArray(f.frameIds)||!f.frameIds.every(text))) ||
      frames.length!==m?.frames?.length || frames.some((id,i)=>m.frames[i]?.id!==id) ||
      !Array.isArray(m?.frames) || !m.frames.length || !Array.isArray(m.notes) ||
      m.frames.some(f=>!text(f?.id)||!text(f.stamp)) ||
      m.notes.some(q=>![q?.id,q?.quote,q?.reason,q?.verdict].every(text) ||
          !Number.isInteger(q.paragraph) || q.paragraph<1 || !u.concepts.some(c=>c.term===q.basis)) ||
      ![t?.answer,t?.why,t?.verify].every(s=>text(s)&&!/^(待.*|略|未知|无|TBD|TODO|N\/A|[.。…?？-]+)$/i.test(s.trim())) ||
      new Set([u.question,t.answer,t.why,t.verify].map(s=>s.replace(/\s+/g,''))).size!==4) {
    throw Error('Each course unit needs material, figures, bridges, concepts and a solved transfer question')
  }
}

function validate(plan) {
  if (!Array.isArray(plan?.units) || !plan.units.length) throw Error('units required')
  const ids = new Set()
  const focusKeys = new Set()
  const inventory = new Set()
  for (const u of plan.units) {
    if (!text(u?.target) || ids.has(u.target) || !text(u.question) ||
        !Array.isArray(u.chain) || u.chain.length < 2 || !u.chain.every(text) ||
        new Set(u.chain.map(x=>x.trim())).size !== u.chain.length || !Array.isArray(u.figures)) {
      throw Error('Each unit needs a unique target, question, ordered distinct chain and figures')
    }
    if (u.prompts !== undefined && (!Array.isArray(u.prompts) || u.prompts.some(q =>
      !text(q?.ask) || !Array.isArray(q.spoilers) || q.spoilers.length===0 || !q.spoilers.every(text)))) {
      throw Error('Each prompt needs ask and nonempty spoilers')
    }
    if (u.bridges !== undefined && (!Array.isArray(u.bridges) || !u.bridges.length ||
        u.bridges.some(b => {
          if (!Array.isArray(b?.basics) || !b.basics.length) return true
          const parts = [b.need,...b.basics,b.use,b.result]
          return !parts.every(text) || new Set(parts.map(s=>s.replace(/\s+/g,''))).size !== parts.length
        }))) {
      throw Error('Each bridge needs distinct need, nonempty basics, use and result')
    }
    ids.add(u.target)
    if (!Array.isArray(u.concepts) || !u.concepts.length) {
      if (u.concepts !== undefined || !Array.isArray(u.applies) || !u.applies.length || !u.applies.every(text))
        throw Error('Register concepts or name the earlier concepts applied in '+u.target)
    }
    for (const c of u.concepts || []) {
      const fields = ['term','definition','authority','locator','form','plain','event']
      if (!fields.every(k=>text(c?.[k])&&!/^(待.*|略|参考资料|未知|无|TBD|TODO|N\/A|[.。…?？-]+)$/i.test(c[k].trim())) ||
          !['原文','译文','中文释义','综合释义'].includes(c.form) ||
          !referenceOK(c) ||
          !c.definition.includes(c.term.trim()) || inventory.has(c.term.trim()) ||
          new Set([c.term,c.definition,c.plain,c.event].map(t=>t.replace(/\s+/g,''))).size!==4)
        throw Error('Invalid or duplicate core concept in '+u.target)
      inventory.add(c.term.trim())
    }
    if(plan.mode==='course') validateCourse(u)
    for (const f of u.figures) {
      if (f?.focus !== undefined) {
        const {key,box,sha256,alt,source} = f.focus || {}
        if (!text(alt) || !text(source) || !text(key) || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$/.test(key) || focusKeys.has(key) ||
            !text(sha256) || !/^[a-f0-9]{64}$/i.test(sha256) || !Array.isArray(box) || box.length!==4 ||
            !box.every(v=>Number.isInteger(v) && v>=0 && v<=16384) || !box[2] || !box[3] ||
            f.pair || f.frameIds?.length) throw Error('focus needs a unique key, source, alt, box and sha256 for one still')
        focusKeys.add(key)
      }
      if (f?.pair !== undefined && typeof f.pair !== 'boolean') throw Error('pair must be boolean')
      if (![f?.caption,f?.before,f?.after].every(text) || !(Number.isFinite(f.minWidth) && f.minWidth > 0)) {
        throw Error('Each figure needs caption, before, after and positive minWidth in CSS pixels')
      }
    }
  }
  for (const u of plan.units) {
    if (u.applies !== undefined && (!Array.isArray(u.applies) || u.applies.some(t=>!inventory.has(t))))
      throw Error('Unknown applied concept in '+u.target)
    if (u.depends !== undefined && (!Array.isArray(u.depends) || !u.depends.length ||
        u.depends.some(d => !ids.has(d?.from) || d.from === u.target ||
          ![d.taught,d.recall,d.use].every(text) || d.recall.trim() === d.use.trim()))) {
      throw Error('depends needs a different registered unit, taught, recall and use')
    }
  }
}

// This function runs in an isolated browser. Only visible teaching text counts.
// Only the image behind an explicitly registered reading window may be larger than the window.
async function verifiedFocus(page, units) {
  const verified=[]
  for (const f of units.flatMap(u=>u.figures)) {
    if (!f.focus) continue
    const {key,sha256}=f.focus
    const src=await page.evaluate(id=>{
      const frames=document.querySelectorAll('figure.jj-frame[data-focus="'+id+'"]')
      if (frames.length!==1) return ''
      const img=frames[0].querySelector(':scope > .jj-window > img')
      if (!img || img.hasAttribute('srcset') || img.currentSrc!==img.src) return ''
      return img.getAttribute('src')
    },key)
    const data=src?.match(/^data:image\/(?:png|jpeg);base64,([A-Za-z0-9+/]+=*)$/)
    if (data && hash(Buffer.from(data[1],'base64'))===sha256.toLowerCase()) verified.push(key)
  }
  return verified
}

function measure({units,mode,verifiedKeys}) {
  const issues = [], images = [], width = innerWidth
  const clean = t => t.replace(/\s+/g, '')
  const visible = el => el.getClientRects().length && el.getBoundingClientRect().width > 0 &&
    el.checkVisibility({opacityProperty:true,visibilityProperty:true})
  // innerText alone includes fully transparent descendants and zero-size glyphs.
  const cache=new WeakMap()
  const spoken = el => clean(visibleText(el))
  const visibleText = el => {
    if (cache.has(el)) return cache.get(el)
    const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT)
    const fragments=[]
    while (walker.nextNode()) {
      const p=walker.currentNode.parentElement
      if (!walker.currentNode.textContent.trim() || !visible(p) || parseFloat(getComputedStyle(p).fontSize)<1) continue
      if (/rgba\(.+,\s*0\)$/.test(getComputedStyle(p).color)) continue
      const range=document.createRange()
      range.selectNodeContents(walker.currentNode)
      const rect=range.getBoundingClientRect()
      if(rect.height<1||rect.width<1||rect.right<0||rect.left>width)continue
      let cut=false
      for(let a=p;a&&a!==document.body;a=a.parentElement){
        const st=getComputedStyle(a)
        if(!['hidden','clip'].includes(st.overflowY)&&!['hidden','clip'].includes(st.overflowX))continue
        const b=a.getBoundingClientRect()
        if((['hidden','clip'].includes(st.overflowY)&&(rect.top>=b.bottom||rect.bottom<=b.top||b.height<2))||
           (['hidden','clip'].includes(st.overflowX)&&(rect.left>=b.right||rect.right<=b.left||b.width<2))){
          cut=true;break
        }
      }
      if(!cut)fragments.push(walker.currentNode.textContent)
    }
    const result=fragments.join('')
    cache.set(el,result)
    return result
  }
  const focusKeys=new Set(verifiedKeys)
  const isNote=el=>mode!=='course' &&
    el.matches('figure.jj-frame[data-focus] > p:is([data-look],[data-readout])') &&
    !el.parentElement.parentElement?.closest('figure') && focusKeys.has(el.parentElement.dataset.focus)
  const paragraphs = root => [...root.querySelectorAll('p,pre,li,blockquote,td,summary,h2,h3')]
    .filter(x=>visible(x) && !x.closest('nav,aside,[hidden],[data-answer],dialog') &&
      (!x.closest('figure') || isNote(x)) && !x.querySelector('p,li'))
  function clippedText(el) {
    if (el.scrollWidth>el.clientWidth+2 || el.scrollHeight>el.clientHeight+2) return true
    const range=document.createRange()
    range.selectNodeContents(el)
    const rects=[...range.getClientRects()]
    for(let a=el; a; a=a.parentElement) {
      const style=getComputedStyle(a)
      if(style.clipPath!=='none' || style.maskImage!=='none' || style.clip!=='auto') return true
      const x=['clip','hidden'].includes(style.overflowX)
      const y=['clip','hidden'].includes(style.overflowY)
      if(!x && !y) continue
      const b=a.getBoundingClientRect()
      if(rects.some(r=>(x && (r.left<b.left-2 || r.right>b.right+2)) ||
                       (y && (r.top<b.top-2 || r.bottom>b.bottom+2)))) return true
    }
    return false
  }
  const issue = (target,code,detail) => issues.push({width,target,code,detail})
  const blocks = [...document.querySelectorAll('[data-core]')]
  const seen = new Set()
  const courses=[...document.querySelectorAll('[data-course]')]
  if (mode!=='course' && document.querySelector('[data-course],[data-frame],[data-note]'))
    issue('page','course_plan_required','course')
  if (mode==='course' && (courses.length!==units.length || courses.some((node,i)=>node.id!==units[i].target)))
    issue('page','course_inventory','data-course')

  function focusWindow(fig, f, target) {
    const {key,box,sha256}=f.focus
    const windowEl=fig.querySelector(':scope > .jj-window')
    const img=windowEl?.querySelector(':scope > img')
    const exact=['p[data-look]','div.jj-window','figcaption','p[data-readout]']
    if (fig.children.length!==exact.length || !exact.every((selector,i)=>fig.children[i].matches(selector)) ||
        fig.querySelectorAll('[data-look],[data-readout]').length!==2 ||
        fig.querySelectorAll(':scope > figcaption > strong, :scope > figcaption > span').length!==2)
      issue(target,'focus_structure',f.caption)
    if (fig.dataset.focus!==key || !verifiedKeys.includes(key) || fig.dataset.digest!==sha256.toLowerCase() ||
        fig.querySelectorAll('img,svg').length!==1 || !img || !visible(img)) {
      issue(target,'focus_source',f.caption)
      return null
    }
    const title=fig.querySelector(':scope > figcaption > strong')
    const source=fig.querySelector(':scope > figcaption > span')
    if (!title || !source || !visible(title) || !visible(source) || clippedText(title) || clippedText(source) ||
        spoken(title)!==clean(f.caption) || spoken(source)!==clean(f.focus.source) ||
        img.alt!==f.focus.alt) issue(target,'focus_note',f.caption)
    const [x,y,w,h]=box
    const frame=windowEl.getBoundingClientRect(), image=img.getBoundingClientRect()
    const style=getComputedStyle(windowEl), imageStyle=getComputedStyle(img)
    // A fixed object-position moves the painted bitmap without changing its DOM box.
    // Percentage positions remain aligned when the natural aspect ratio is preserved.
    const aligned=imageStyle.objectPosition.split(' ').every(value=>
      value==='0px' || (value.endsWith('%') && parseFloat(value)>=0 && parseFloat(value)<=100))
    const scale=frame.width/w
    const deltas=[frame.height-h*scale, image.width-img.naturalWidth*scale,
      image.height-img.naturalHeight*scale, image.left-frame.left+x*scale, image.top-frame.top+y*scale]
    if (fig.dataset.window!==box.join(',') || x+w>img.naturalWidth || y+h>img.naturalHeight ||
        style.overflowX!=='hidden' || style.overflowY!=='hidden' ||
        !aligned || !['fill','contain','cover'].includes(imageStyle.objectFit) || imageStyle.content!=='normal' ||
        imageStyle.filter!=='none' || style.filter!=='none' || getComputedStyle(fig).filter!=='none' ||
        [style,imageStyle].some(s=>s.transform!=='none' || s.scale!=='none' || s.rotate!=='none' ||
          s.translate!=='none' || s.clip!=='auto' || s.clipPath!=='none' || s.maskImage!=='none') ||
        deltas.some(d=>Math.abs(d)>1)) issue(target,'focus_geometry',f.caption)
    return windowEl
  }

  function checkCourse(root,u) {
    const {target,material,transfer}=u
    const frames=[...root.querySelectorAll('[data-frame]')]
    if (frames.length!==material.frames.length) issue(target,'course_frame','count')
    for (const f of material.frames) {
      const hits=frames.filter(el=>el.dataset.frame===f.id)
      const img=hits[0],cap=img?.closest('figure')?.querySelector('figcaption')
      if (hits.length!==1 || !img.matches('img') || !visible(img) || !cap || !visible(cap))
        issue(target,'course_frame',f.id)
    }
    const notes=[...root.querySelectorAll('[data-note]')]
    if (notes.length!==material.notes.length) issue(target,'course_note','count')
    for (const n of material.notes) {
      const hits=notes.filter(el=>el.dataset.note===n.id)
      const el=hits[0], phrases=n.display==='integrated'?[n.reason]:
        ['AI 总结','第'+n.paragraph+'段',n.quote,n.verdict,n.reason]
      if (hits.length!==1 || !visible(el) || el.dataset.basis!==n.basis ||
          !phrases.every(s=>spoken(el).includes(clean(s)))) issue(target,'course_note',n.id)
    }
    const tasks=root.querySelectorAll('details[data-exercise]')
    const task=tasks[0],question=task?.querySelector(':scope > summary')
    if (tasks.length!==1 || task.open || !question || !visible(question) || !spoken(question).includes(clean(u.question))) {
      issue(target,'course_question',u.question)
      return
    }
    const answer=clean(transfer.answer),query=clean(u.question)
    const earlier=spoken(root).replace(query,'')
    if(earlier.includes(answer)) issue(target,'early_answer',u.question)
    task.open=true
    const parts=[...task.children].filter(el=>el!==question && visible(el))
    const solution=parts.map(spoken).join('\n')
    let at=0
    for (const phrase of [transfer.answer,transfer.why,transfer.verify]) {
      const idx=solution.indexOf(clean(phrase),at)
      if (idx<0) {issue(target,'course_solution',phrase);break}
      at=idx+clean(phrase).length
    }
    task.open=false
  }
  if (document.documentElement.scrollWidth > width+1) issue('page','horizontal_overflow',document.documentElement.scrollWidth)
  for (const u of units) {
    const target = u.target
    const nodes = [...document.querySelectorAll('[id]')].filter(x=>x.id===target)
    if (nodes.length !== 1 || !visible(nodes[0])) {
      issue(target,'missing_unit',u.question)
      continue
    }
    const root = nodes[0]
    if (mode==='course') checkCourse(root,u)
    for (const key of u.applies || []) {
      const prev=blocks.find(el=>el.dataset.core===key)
      if (!prev || !(prev.compareDocumentPosition(root) & Node.DOCUMENT_POSITION_FOLLOWING))
        issue(target,'late_core',key)
    }
    for (const c of u.concepts || []) {
      const hits = blocks.filter(el=>root.contains(el) && el.dataset.core===c.term)
      if (hits.length!==1) {issue(target,'missing_core',c.term);continue}
      const block=hits[0]
      seen.add(block)
      const parts=[...block.querySelectorAll('[data-part]')]
      const keys=['definition','source','plain','event']
      if (parts.map(p=>p.dataset.part).join()!==keys.join()) {
        issue(target,'core_order',c.term)
        continue
      }
      for (const [i,part] of parts.entries()) {
        const key=keys[i], phrase=key==='source'?c.form+c.authority+c.locator:c[key]
        const wrongLink=key==='source' && c.url && ![part,...part.querySelectorAll('a[href]')].some(a=>
          a.matches('a[href]') && visible(a) && spoken(a) && a.getAttribute('href')===c.url)
        if (wrongLink || !visible(part) || !spoken(part).includes(clean(phrase)) || part.closest('details:not([open])'))
          issue(target,'core_'+key,c.term)
        if (i && part.getBoundingClientRect().top < parts[i-1].getBoundingClientRect().top-1)
          issue(target,'core_order',c.term)
      }
      const earlier=[...root.querySelectorAll('p,li,blockquote,dd,td')].filter(el=>visible(el)&&
        (el.compareDocumentPosition(block) & Node.DOCUMENT_POSITION_FOLLOWING))
      if (earlier.some(el=>[c.plain,c.event].some(t=>spoken(el).includes(clean(t)))))
        issue(target,'core_order',c.term)
    }
    // Only compare explicit answer fragments with text visible up to the question.
    // A heading, caption or the question itself can reveal the answer.
    for (const q of u.prompts || []) {
      const blocks = [...root.querySelectorAll('summary,button,p,h1,h2,h3,h4,figcaption,td,th,pre,li,label')].filter(visible)
      const end = blocks.findIndex(b=>spoken(b).includes(clean(q.ask)))
      if (end < 0) {
        issue(target,'missing_prompt',q.ask)
        continue
      }
      const before = blocks.slice(0,end+1).map(spoken).join('\\n')
      for (const answer of q.spoilers) {
        if (before.includes(clean(answer))) issue(target,'early_answer',q.ask)
      }
    }
    const prose = paragraphs(root)
    const content = prose.map(spoken).join('\n')
    for (const d of u.depends || []) {
      const source = document.getElementById(d.from)
      const taught = source && paragraphs(source).find(el=>spoken(el).includes(clean(d.taught)))
      if (!taught) issue(target,'missing_prerequisite',d.from+' '+d.taught)
      else if (!(taught.compareDocumentPosition(root) & Node.DOCUMENT_POSITION_FOLLOWING))
        issue(target,'late_prerequisite',d.from+' '+d.taught)
      const first = content.indexOf(clean(d.use))
      if (first < 0) issue(target,'missing_application',d.use)
      else if (!content.slice(0,first).includes(clean(d.recall)))
        issue(target,'missing_recall',d.recall+' → '+d.use)
    }
    // Anchor at the first application. A later recap cannot repair a premature jump.
    for (const b of u.bridges || []) {
      const use = clean(b.use), first = content.indexOf(use)
      if (first < 0) {
        issue(target,'missing_application',b.use)
        continue
      }
      for (const phrase of [b.need,...b.basics]) {
        if (content.slice(0,first).includes(clean(phrase))) continue
        const code = content.includes(clean(phrase)) ? 'premature_use' :
          phrase === b.need ? 'missing_need' : 'missing_basis'
        issue(target,code,phrase+' → '+b.use)
      }
      if (!content.includes(clean(b.result),first+use.length)) issue(target,'missing_decision',b.result)
    }
    let start = 0
    for (const phrase of u.chain) {
      const s = clean(phrase), at = content.indexOf(s,start)
      if (at === -1) issue(target,content.includes(s)?'out_of_order':'missing_step',phrase)
      else start = at+s.length
    }
    for (const el of prose) {
      const box=el.getBoundingClientRect()
      if (el.scrollWidth > el.clientWidth+2 || el.scrollHeight > el.clientHeight+2 ||
          box.left < -1 || box.right > width+1) issue(target,'text_overflow',spoken(el).slice(0,32))
    }
    const figures = [...root.querySelectorAll('figure')].filter(visible)
    const planned = new Set()
    for(const f of u.figures) {
      // Locate a clipped caption by its authored text so that geometry is still checked.
      const found=f.focus ? figures.filter(x=>x.matches('.jj-frame') && x.dataset.focus===f.focus.key) :
        figures.filter(x=>!x.matches('.jj-frame[data-focus]') && [...x.querySelectorAll('figcaption')].some(c=>
          clean(c.textContent).includes(clean(f.caption))))
      const fig=found[0]
      if(found.length!==1){ issue(target,f.focus?'focus_source':'missing_or_ambiguous_figure',f.caption); continue }
      if(![...fig.querySelectorAll('figcaption')].some(c=>visible(c)&&spoken(c).includes(clean(f.caption))))
        issue(target,'hidden_caption',f.caption)
      if (planned.has(fig)) issue(target,'repeated_figure',f.caption)
      planned.add(fig)
      if (mode==='course'){
        const captures=[...fig.querySelectorAll('img[data-frame]')]
        const frameIds=captures.map(el=>el.dataset.frame)
        // The Chinese reading order for paired stills is left to right, then top to bottom.
        const bounds=captures.map(el=>el.getBoundingClientRect())
        for(let j=1;j<bounds.length;j++){
          const a=bounds[j-1],b=bounds[j]
          if(b.bottom<=a.top || (b.top<a.bottom-1 && b.left<a.right-1))
            issue(target,'frame_visual_order',f.caption)
        }
        if(JSON.stringify(f.frameIds||[])!==JSON.stringify(frameIds)) issue(target,'course_frame',f.caption)
        if(frameIds.length){
          const cap=fig.querySelector(':scope > figcaption')
          const times=cap&&visibleText(cap).match(/(?<![\d:.])\d{2,}:\d\d:\d\d(?:\.\d+)?(?![\d.]|:\d)/g)
          const expected=frameIds.map(id=>u.material.frames.find(x=>x.id===id)?.stamp)
          if(JSON.stringify(times)!==JSON.stringify(expected)) issue(target,'course_frame',f.caption)
        }
      }
      const focus=f.focus && focusWindow(fig,f,target)
      if (!f.focus && fig.matches('figure.jj-frame[data-focus]')) issue(target,'unplanned_focus',f.caption)
      const near=prose.filter(x=>!x.contains(fig))
      const preceding=f.focus ? fig.querySelector(':scope > p[data-look]') :
        near.filter(x=>x.compareDocumentPosition(fig)&Node.DOCUMENT_POSITION_FOLLOWING).at(-1)
      const following=f.focus ? fig.querySelector(':scope > p[data-readout]') :
        near.find(x=>x.compareDocumentPosition(fig)&Node.DOCUMENT_POSITION_PRECEDING)
      for (const [el,key] of [[preceding,'before'],[following,'after']]) {
        if(!el || !visible(el) || (f.focus ? spoken(el)!==clean(f[key]) : !spoken(el).includes(clean(f[key])))) {
          issue(target,'missing_reading',f.caption+' '+key+' '+f[key])
          continue
        }
        if(focus && clippedText(el)) issue(target,'text_overflow',f.caption+' '+key)
        const box=(focus||fig).getBoundingClientRect(), words=el.getBoundingClientRect()
        if(focus && (key==='before' ? words.bottom>box.top+2 : words.top<box.bottom-2))
          issue(target,'focus_order',f.caption+' '+key)
        if(Math.max(words.top-box.bottom,box.top-words.bottom)>innerHeight/2) issue(target,'detached',f.caption+' '+key)
      }
      const media=[...fig.querySelectorAll('img,svg,[role="img"][aria-label]')].filter(visible)
      if(!media.length) issue(target,'missing_image',f.caption)
      if (f.pair) {
        const sources = new Set(media.filter(el=>el.tagName==='IMG')
          .map(el=>(el.currentSrc || '').split('#')[0]).filter(Boolean))
        if (sources.size < 2) issue(target,'missing_pair',f.caption)
      }
      for (const img of media) {
        const surface=focus || img
        const rect=surface.getBoundingClientRect()
        let left=Math.max(0,rect.left),right=Math.min(width,rect.right)
        let top=rect.top,bottom=rect.bottom
        for(let p=surface.parentElement;p;p=p.parentElement) {
          if(p!==document.documentElement && getComputedStyle(p).overflowY!=='visible') {
            const b=p.getBoundingClientRect()
            top=Math.max(top,b.top);bottom=Math.min(bottom,b.bottom)
          }
          if(getComputedStyle(p).overflowX!=='visible') {
            const b=p.getBoundingClientRect()
            left=Math.max(left,b.left);right=Math.min(right,b.right)
          }
        }
        if (bottom-top<rect.height-2 || (focus && right-left<rect.width-2)) issue(target,'clipped_figure',f.caption)
        const px=Math.round(right-left)
        images.push({width,target,caption:f.caption,px})
        if(img.tagName==='IMG' && (!img.complete || !img.naturalWidth)) issue(target,'decode',f.caption)
        if(px<f.minWidth || rect.height<=0) issue(target,'small_figure',f.caption+' '+px+'px')
      }
    }
    for (const fig of figures) {
      if (!planned.has(fig)) issue(target,'unplanned_figure',spoken(fig).slice(0,44))
    }
    for (const img of root.querySelectorAll('img')) {
      if (visible(img) && !img.closest('figure')) issue(target,'image_outside_figure',img.alt || 'img')
    }
  }
  for (const block of blocks) if(!seen.has(block)) issue('page','unplanned_core',block.dataset.core)
  return {issues,images}
}

async function inspect(source,plan,executablePath) {
  validate(plan)
  const {chromium}=require('playwright')
  const browser=await chromium.launch({executablePath,chromiumSandbox:true,headless:true})
  try {
    const ctx=await browser.newContext({offline:true,javaScriptEnabled:false,serviceWorkers:'block'})
    await ctx.route('**/*',r=>r.abort())
    const page=await ctx.newPage()
    const policy='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; form-action \'none\'; base-uri \'none\'">'
    await page.setContent('<!doctype html>'+policy+source,{timeout:45000})
    await page.evaluate(async()=>{
      document.querySelectorAll('img').forEach(i=>i.loading='eager')
      await Promise.allSettled([...document.images].map(i=>i.decode()))
      await document.fonts.ready
    })
    const issues=[],images=[]
    const verifiedKeys=await verifiedFocus(page,plan.units)
    for(const width of [360,768,1024,1440]) {
      await page.setViewportSize({width,height:820})
      const result=await page.evaluate(measure,{units:plan.units,mode:plan.mode,verifiedKeys})
      issues.push(...result.issues)
      images.push(...result.images)
    }
    return {status:issues.length?'revise':'reader_required',html:hash(source),plan:hash(JSON.stringify(plan)),
      issues,images,questions:plan.units.map(u=>[u.target,u.question]),
      concepts:plan.units.flatMap(u=>(u.concepts||[]).map(c=>c.term)),
      pending:['core_inventory','source_fidelity','source_coverage','technical_accuracy','figure_legibility','independent_answer','live_interactions','print']}
  } finally {await browser.close()}
}
module.exports={inspect}
if(require.main===module) {
  const [doc,plan,exe]=process.argv.slice(2)
  Promise.resolve().then(()=>inspect(fs.readFileSync(doc,'utf8'),JSON.parse(fs.readFileSync(plan,'utf8').replace(/^\uFEFF/,'')),exe))
    .then(result=>{console.log(JSON.stringify(result));process.exitCode=result.issues.length?2:0})
    .catch(e=>{console.error(e.message);process.exitCode=2})
}
