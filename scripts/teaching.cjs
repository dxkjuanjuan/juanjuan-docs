// Offline geometry and teaching sequence checks. Does not evaluate the student's answer.
'use strict'
const fs = require('node:fs')
const {createHash} = require('node:crypto')
const hash = data => createHash('sha256').update(data).digest('hex')
const text = s => typeof s === 'string' && s.trim().length > 0

function validate(plan) {
  if (!Array.isArray(plan?.units) || !plan.units.length) throw Error('units required')
  const ids = new Set()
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
    for (const f of u.figures) {
      if (f?.pair !== undefined && typeof f.pair !== 'boolean') throw Error('pair must be boolean')
      if (![f?.caption,f?.before,f?.after].every(text) || !(Number.isFinite(f.minWidth) && f.minWidth > 0)) {
        throw Error('Each figure needs caption, before, after and positive minWidth in CSS pixels')
      }
    }
  }
  for (const u of plan.units) {
    if (u.depends !== undefined && (!Array.isArray(u.depends) || !u.depends.length ||
        u.depends.some(d => !ids.has(d?.from) || d.from === u.target ||
          ![d.taught,d.recall,d.use].every(text) || d.recall.trim() === d.use.trim()))) {
      throw Error('depends needs a different registered unit, taught, recall and use')
    }
  }
}

// This function runs in an isolated browser. Only visible teaching text counts.
function measure(units) {
  const issues = [], images = [], width = innerWidth
  const clean = t => t.replace(/\s+/g, '')
  const visible = el => el.getClientRects().length && el.getBoundingClientRect().width > 0 &&
    el.checkVisibility({opacityProperty:true,visibilityProperty:true})
  const spoken = el => clean(el.innerText || '')
  const paragraphs = root => [...root.querySelectorAll('p,pre,li,blockquote,td,summary,h2,h3')]
    .filter(x=>visible(x) && !x.closest('figure,nav,aside') && !x.querySelector('p,li'))
  const issue = (target,code,detail) => issues.push({width,target,code,detail})
  if (document.documentElement.scrollWidth > width+1) issue('page','horizontal_overflow',document.documentElement.scrollWidth)
  for (const u of units) {
    const target = u.target
    const nodes = [...document.querySelectorAll('[id]')].filter(x=>x.id===target)
    if (nodes.length !== 1 || !visible(nodes[0])) {
      issue(target,'missing_unit',u.question)
      continue
    }
    const root = nodes[0]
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
      const found=figures.filter(x=>[...x.querySelectorAll('figcaption')].some(c=>visible(c)&&spoken(c).includes(clean(f.caption))))
      const fig=found[0]
      if(found.length!==1){ issue(target,'missing_or_ambiguous_figure',f.caption); continue }
      if (planned.has(fig)) issue(target,'repeated_figure',f.caption)
      planned.add(fig)
      const near=prose.filter(x=>!x.contains(fig))
      const preceding=near.filter(x=>x.compareDocumentPosition(fig)&Node.DOCUMENT_POSITION_FOLLOWING).at(-1)
      const following=near.find(x=>x.compareDocumentPosition(fig)&Node.DOCUMENT_POSITION_PRECEDING)
      for (const [el,key] of [[preceding,'before'],[following,'after']]) {
        if(!el || !spoken(el).includes(clean(f[key]))) {
          issue(target,'missing_reading',f.caption+' '+key+' '+f[key])
          continue
        }
        const box=fig.getBoundingClientRect(), words=el.getBoundingClientRect()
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
        const rect=img.getBoundingClientRect()
        let left=Math.max(0,rect.left),right=Math.min(width,rect.right)
        for(let p=img.parentElement;p;p=p.parentElement) {
          if(getComputedStyle(p).overflowX!=='visible') {
            const b=p.getBoundingClientRect()
            left=Math.max(left,b.left);right=Math.min(right,b.right)
          }
        }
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
    for(const width of [360,768,1024,1440]) {
      await page.setViewportSize({width,height:820})
      const result=await page.evaluate(measure,plan.units)
      issues.push(...result.issues)
      images.push(...result.images)
    }
    return {status:issues.length?'revise':'reader_required',html:hash(source),plan:hash(JSON.stringify(plan)),
      issues,images,questions:plan.units.map(u=>[u.target,u.question]),
      pending:['source_coverage','technical_accuracy','figure_legibility','independent_answer','live_interactions','print']}
  } finally {await browser.close()}
}
module.exports={inspect}
if(require.main===module) {
  const [doc,plan,exe]=process.argv.slice(2)
  Promise.resolve().then(()=>inspect(fs.readFileSync(doc,'utf8'),JSON.parse(fs.readFileSync(plan,'utf8').replace(/^\uFEFF/,'')),exe))
    .then(result=>{console.log(JSON.stringify(result));process.exitCode=result.issues.length?2:0})
    .catch(e=>{console.error(e.message);process.exitCode=2})
}
