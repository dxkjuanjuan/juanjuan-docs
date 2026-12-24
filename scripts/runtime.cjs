// Only for HTML you authored or already trust. Inline page JavaScript WILL run.
'use strict'
const fs=require('node:fs')
const {createHash}=require('node:crypto')
const digest=data=>createHash('sha256').update(data).digest('hex')
const text=s=>typeof s==='string'&&!!s.trim()
const widths=[320,390,768,1024,1440]

function validate(plan) {
  if (!Array.isArray(plan?.states)||!plan.states.length) throw Error('states required')
  const seen=new Set()
  for(const s of plan.states){
    if (!text(s?.name)||seen.has(s.name)||!Array.isArray(s.steps)||!Array.isArray(s.expect)||
        !s.expect.length||!s.expect.every(e=>text(e?.selector)&&
          (e.contains===undefined||text(e.contains))&&
          (e.attributes===undefined||(e.attributes&&typeof e.attributes==='object'&&
            !Array.isArray(e.attributes)&&Object.keys(e.attributes).length>0&&
            Object.entries(e.attributes).every(([k,v])=>text(k)&&typeof v==='string')))&&
          (e.changed===undefined||['text','value','class','expanded'].includes(e.changed))&&
          ['oneLine','inView','focus','pan'].every(k=>e[k]===undefined||typeof e[k]==='boolean'))||
        (s.hidden!==undefined&&(!Array.isArray(s.hidden)||!s.hidden.every(text)))||
        (s.widths!==undefined&&(!Array.isArray(s.widths)||!s.widths.length||!s.widths.every(w=>widths.includes(w)))))
      throw Error('invalid state or expectation')
    seen.add(s.name)
    for(const a of s.steps){
      const keys=['click','fill','press','scroll','wait'].filter(k=>text(a?.[k]))
      if(keys.length!==1||(['fill','press'].includes(keys[0])&&typeof a.value!=='string'))
        throw Error('Each state action needs a single selector and, for fill or press, a value')
    }
  }
  if(widths.some(w=>!plan.states.some(s=>!s.widths||s.widths.includes(w)))) throw Error('missing state for a viewport')
}

async function apply(page,step){
  if(step.click) return page.locator(step.click).click()
  if(step.press) return page.locator(step.press).press(step.value)
  if(step.fill) return page.locator(step.fill).fill(step.value)
  if(step.scroll) return page.locator(step.scroll).scrollIntoViewIfNeeded()
  return page.locator(step.wait).waitFor({state:'visible'})
}

// Capture both ends of a declared transition, without returning page text in reports.
function observations(items){
  return items.map(({selector,changed})=>{
    if(!changed) return null
    const el=document.querySelector(selector)
    if(!el)return null
    if(changed==='value')return el.value
    if(changed==='class')return el.getAttribute('class')
    if(changed==='expanded')return el.getAttribute('aria-expanded')
    return el.innerText.trim()
  })
}

// Executed after each task, not just when the first page opens.
function inspectState(s){
  const issues=[]
  const problem=(selector,code)=>issues.push({selector,code})
  if(document.documentElement.scrollWidth>innerWidth+1) problem('html','overflow')
  const visible=el=>el.getClientRects().length&&el.checkVisibility({opacityProperty:true,visibilityProperty:true})
  for(const selector of s.hidden||[]) {
    if([...document.querySelectorAll(selector)].some(visible))problem(selector,'still_visible')
  }
  for(const item of s.expect){
    const {selector,contains,oneLine,inView,focus}=item
    const matches=[...document.querySelectorAll(selector)].filter(visible)
    if(matches.length!==1){problem(selector,matches.length?'ambiguous':'unreadable');continue}
    const el=matches[0],rect=el.getBoundingClientRect(),style=getComputedStyle(el)
    for(const [k,v] of Object.entries(item.attributes||{})){
      if(el.getAttribute(k)!==v) problem(selector,'wrong_attribute')
      // CSS geometry can override a correct SVG presentation attribute.
      if(el instanceof SVGRectElement && ['x','y','width','height'].includes(k) &&
         v.trim() && Number.isFinite(Number(v)) && Math.abs(el.getBBox()[k]-Number(v))>.01)
        problem(selector,'wrong_geometry')
    }
    if(focus&&document.activeElement!==el) problem(selector,'focus')
    if(!rect.width||!rect.height||parseFloat(style.fontSize)<1) problem(selector,'unreadable')
    const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT), fragments=[],ys=[]
    while(walker.nextNode()){
      const node=walker.currentNode,p=node.parentElement
      if(!node.textContent.trim()||!visible(p))continue
      const css=getComputedStyle(p)
      if(parseFloat(css.fontSize)<1||/rgba\(.+,\s*0\)$/.test(css.color)){
        problem(selector,'unreadable')
        continue
      }
      fragments.push(node.textContent)
      if(oneLine){
        const r=document.createRange()
        r.selectNodeContents(node)
        for(const b of r.getClientRects())if(b.width>0)ys.push(b.top+b.height/2)
      }
    }
    const clean=x=>x.replace(/\s+/g,'')
    if(contains&&!clean(fragments.join('')).includes(clean(contains))) problem(selector,'wrong_text')
    if(oneLine&&ys.length&&Math.max(...ys)-Math.min(...ys)>parseFloat(style.fontSize)*.65)
      problem(selector,'split_label')
    let horizontal=false
    if(item.pan){
      for(let p=el.parentElement;p&&p!==document.body;p=p.parentElement){
        if(!['auto','scroll'].includes(getComputedStyle(p).overflowX)||p.scrollWidth<=p.clientWidth)continue
        const original=p.scrollLeft,b=p.getBoundingClientRect()
        p.scrollTo({left:0,behavior:'instant'})
        const first=el.getBoundingClientRect().left>=b.left-1
        p.scrollTo({left:p.scrollWidth,behavior:'instant'})
        horizontal=first&&el.getBoundingClientRect().right<=b.right+1&&b.left>=-1&&b.right<=innerWidth+1
        p.scrollTo({left:original,behavior:'instant'})
        break
      }
    }
    if(el.scrollWidth>el.clientWidth+2||el.scrollHeight>el.clientHeight+2||
       (!horizontal&&(rect.left < -1||rect.right>innerWidth+1))) problem(selector,'clipped')
    for(let p=el.parentElement;p&&p!==document.body;p=p.parentElement){
      const s=getComputedStyle(p),b=p.getBoundingClientRect()
      if((['clip','hidden'].includes(s.overflowY)&&(b.top>rect.top+2||b.bottom<rect.bottom-2))||
         (['clip','hidden'].includes(s.overflowX)&&(b.left>rect.left+2||b.right<rect.right-2))){
        problem(selector,'clipped')
        break
      }
    }
    if(inView){
      const x=rect.left+rect.width/2,y=rect.top+rect.height/2
      const seen=document.elementFromPoint(x,y)
      if(!seen||!el.contains(seen)) problem(selector,'obscured')
    }
  }
  return issues
}

async function interact(source,plan,executablePath){
  validate(plan)
  const {chromium}=require('playwright')
  const browser=await chromium.launch({headless:true,executablePath,chromiumSandbox:true})
  const issues=[],visited=[]
  try{
    for(const width of widths){
      const ctx=await browser.newContext({offline:true,acceptDownloads:false,serviceWorkers:'block',
        reducedMotion:'reduce',viewport:{width,height:880}})
      try {
        let name='load',served=false
        const add=code=>issues.push({width,name,code})
        const dest='https://handout.invalid/'
        await ctx.route('**/*',async route=>{
          if(!served && route.request().url()===dest && route.request().resourceType()==='document'){
            served=true
            return route.fulfill({status:200,contentType:'text/html; charset=utf-8',body:source,
              headers:{'Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; media-src data:; base-uri 'none'; form-action 'none'"}})
          }
          add('external_resource')
          return route.abort()
        })
        const page=await ctx.newPage()
        page.setDefaultTimeout(3000)
        page.on('pageerror',()=>add('script_error'))
        page.on('popup',async popup=>{add('popup');await popup.close()})
        page.on('console',m=>{if(/Content Security Policy|violates the following/i.test(m.text())) add('external_resource')})
        await page.goto(dest,{timeout:60000})
        for(const state of plan.states){
          if(state.widths&&!state.widths.includes(width)) continue
          name=state.name
          let index=0
          try{
            const before=await page.evaluate(observations,state.expect)
            for(const step of state.steps){index++;await apply(page,step)}
            await page.evaluate(async()=>{
              await document.fonts.ready
              await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))
            })
            const after=await page.evaluate(observations,state.expect)
            const checks=await page.evaluate(inspectState,state)
            state.expect.forEach((item,i)=>{
              if(item.changed&&before[i]===after[i]) checks.push({selector:item.selector,code:'unchanged'})
            })
            for(const check of checks)issues.push({width,name,...check})
            visited.push({width,name})
          }catch(err){
            issues.push({width,name,step:index,code:'action_or_selector',error:err.name})
            break
          }
        }
      }finally{await ctx.close()}
    }
  }finally{await browser.close()}
  return {html:digest(source),plan:digest(JSON.stringify(plan)),visited,issues,
    status:issues.length?'revise':'reader_required',
    pending:['semantic_fidelity','unvisited_states','figure_legibility','print','independent_transfer']}
}
module.exports={interact}
if(require.main===module){
  const [doc,plan,exe]=process.argv.slice(2)
  Promise.resolve().then(()=>interact(fs.readFileSync(doc,'utf8'),
    JSON.parse(fs.readFileSync(plan,'utf8').replace(/^\uFEFF/,'')),exe))
    .then(r=>{console.log(JSON.stringify(r));process.exitCode=r.issues.length?2:0})
    .catch(e=>{console.error(e.message);process.exitCode=2})
}
