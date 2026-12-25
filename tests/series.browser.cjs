'use strict'
const assert=require('node:assert/strict')
const {chromium}=require('playwright')
const fs=require('node:fs')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
const root=path.join(__dirname,fs.existsSync(path.join(__dirname,'../SKILL.md'))?'..':'../skills/juanjuan-docs')
const folder=path.resolve(process.argv[2])
const url=file=>pathToFileURL(path.join(folder,file)).href
const capture=process.argv[3]&&path.resolve(process.argv[3])
if(capture)fs.mkdirSync(capture,{recursive:true})
const files=['01-learn.html','02-recall.html','03-practice.html']
async function main(){
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 try{
  const ctx=await browser.newContext({offline:true, serviceWorkers:'block', reducedMotion:'reduce'})
  const page=await ctx.newPage()
  page.setDefaultTimeout(3200)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.addInitScript(()=>{
   window.copies=[]
   Object.defineProperty(navigator,'clipboard',{value:{writeText:async v=>{
     if(window.deny)throw new Error('no permission')
     if(window.blocked)await new Promise(resolve=>{window.unblock=resolve})
     window.copies.push(v)
   }}})
  })
  const issues=[]
  const probe=await ctx.newPage()
  const addresses=fs.readFileSync(path.join(folder,files[2]),'utf8')
     .replace('data-at="C1"','data-at="192.0.2.1"')
     .replace('data-at="B1"','data-at="192.0.2.10"')
     .replace('把手指移到支点的另一边','测出另一侧力臂')
  await probe.setContent(addresses)
  await probe.click('[data-show=search]')
  for(const q of ['192.0.2.1','192.0.2.1 力臂']){
   await probe.fill('#term',q)
   for(const local of [false,true]){
    await probe.locator('#scope').setChecked(local)
    const links=await probe.locator('#hits a').evaluateAll(a=>a.map(el=>el.hash))
    if(links.join()!=='#op-measure')issues.push({q,local,links})
   }
  }
  for(const width of [390,1440]){
   await probe.setViewportSize({width,height:790})
   await probe.goto(url(files[2])+'#unit-moment')
   await probe.waitForFunction(()=>document.querySelector('nav [aria-current]')?.hash==='#unit-moment')
   await probe.evaluate(async()=>{
     const y=document.getElementById('unit-moment').getBoundingClientRect().top+scrollY
     scrollTo(0,y-innerHeight+1)
     await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
   })
   const tab=await probe.locator('a[data-page="0"]').getAttribute('href')
   if(!tab.endsWith('#unit-arm'))issues.push({width,tab})
   await probe.keyboard.press('g')
   if(!(await probe.innerText('#context-body')).includes('支点位置'))issues.push({width,scope:'context'})
   await probe.keyboard.press('Escape')
   await probe.keyboard.press('f')
   await probe.check('#scope')
   const scope=await probe.locator('#hits a').evaluateAll(a=>a.map(el=>el.hash))
   if(!scope.includes('#op-mirror')||scope.includes('#op-balance'))issues.push({width,scope})
   await probe.keyboard.press('Escape')
   await probe.goto(url(files[2])+'#op-test')
   await probe.waitForFunction(()=>document.querySelector('nav [aria-current]')?.hash==='#unit-moment')
  }
  await probe.goto('about:blank')
  await probe.evaluate(()=>{
    window.copies=[]
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{window.copies.push(s)}}})
  })
  await probe.setViewportSize({width:390,height:820})
  await probe.setContent(fs.readFileSync(path.join(folder,files[2]),'utf8')
    .replace('E3 里先要有能检验平衡的公式。','请先检查输入。'.repeat(100)))
  await probe.locator('#op-balance button').focus()
  await probe.keyboard.press('j')
  const focused=await probe.evaluate(()=>document.activeElement.id)
  if(focused!=='op-solve')issues.push({focus:focused})
  await probe.keyboard.press('Enter')
  if((await probe.evaluate(()=>window.copies.length))!==0)issues.push('invisible copy')
  // The step number and its preparation link occur before the copy control.
  await probe.keyboard.press('Tab')
  await probe.keyboard.press('Tab')
  await probe.keyboard.press('Tab')
  const safe=await probe.evaluate(()=>{
    const b=document.activeElement,r=b.getBoundingClientRect()
    return b.matches('#op-solve [data-copy]')&&r.bottom<=innerHeight&&r.top>document.querySelector('.actions').getBoundingClientRect().bottom
  })
  if(!safe)issues.push('button still out of sight')
  if(safe)await probe.keyboard.press('Enter')
  if((await probe.evaluate(()=>window.copies.join()))!=='=A3*B3/C3')issues.push('visible copy failed')
  await probe.goto(url(files[0]))
  for(const width of [390,1024,1440]){
    await probe.setViewportSize({width,height:820})
    if(width<870)await probe.click('#menu')
    const result=await probe.evaluate(()=>{
      const link=document.querySelector('nav a')
      link.lastChild.textContent='把刻度移到另一端，为什么距离变了，读数却没有变？'
      const number=link.querySelector('span')
      const range=document.createRange()
      range.selectNodeContents(number)
      return {lines:range.getClientRects().length,overflow:link.scrollWidth-link.clientWidth}
    })
    if(result.lines!==1||result.overflow>1)issues.push({width,number:result})
    if(width<870)await probe.keyboard.press('Escape')
  }
  await probe.close()
  assert.deepEqual(issues,[])
  let checks=0
  for(const file of files){
   await page.goto(url(file))
   assert.equal(await page.locator('article').count(),2)
   for(const width of [320,390,780,1024,1440]){
    await page.setViewportSize({width,height:850})
    const bad=await page.evaluate(()=>[...document.querySelectorAll('main,article,p,code,th,td,button,nav a')].filter(el=>{
      const r=el.getBoundingClientRect()
      const head=el.closest('thead')
      // Small screens repeat the column heading at each row, leaving the original for screen readers.
      if(head&&getComputedStyle(head).clipPath!=='none'&&el.closest('.data'))return false
      return r.width&&r.height&&(r.x<-.6||r.right>innerWidth+.7||el.scrollWidth-el.clientWidth>2&&el.clientWidth>0)
    }).map(el=>el.outerHTML.slice(0,70)))
    assert.deepEqual(bad,[],file+' at '+width+' '+bad)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true)
    if(width<=640)assert.equal(await page.evaluate(()=>[...document.querySelectorAll('table.data td')].every(td=>
      getComputedStyle(td,'::before').content.includes(td.dataset.column))),true)
    if(capture&&[390,1440].includes(width))await page.screenshot({path:path.join(capture,file+width+'.png')})
    if(width===390){
     await page.click('#menu')
     await page.click('nav a:last-child')
     assert.equal(await page.locator('#menu').getAttribute('aria-expanded'),'false')
     await page.click('#menu')
     await page.keyboard.press('Escape')
     assert.equal(await page.locator('#menu').getAttribute('aria-expanded'),'false')
     await page.click('footer a')
    }
    checks++
   }
  }
  await page.goto(url(files[0])+'#unit-moment')
  await page.locator('#unit-moment .across a').last().click()
  assert.equal(page.url(),url(files[2])+'#op-balance')
  for(const width of [390,1440]){
   await page.setViewportSize({width,height:790})
   await page.goto(url(files[2])+'#op-solve')
   await page.goto(url(files[2])+'#op-balance')
   await page.waitForFunction(()=>location.hash==='#op-balance')
   const gap=await page.evaluate(()=>document.querySelector('#op-balance .step-id').getBoundingClientRect().top-
     document.querySelector('.actions').getBoundingClientRect().bottom)
   assert.ok(gap>=0,'operation heading under tools at '+width+' by '+(-gap))
  }
  await page.locator('[data-show=context]').click()
  assert.match(await page.innerText('#context-body'),/右力臂/)
  await page.keyboard.press('Escape')
  await page.keyboard.press('f')
  await page.fill('#term','B1 =ABS(B1-A1)')
  assert.equal(await page.locator('#hits a').count(),1,'object mentioned in a formula')
  assert.equal(await page.locator('#hits a').getAttribute('href'),'#op-measure')
  await page.fill('#term','C1')
  assert.equal(await page.locator('#hits li').count(),1)
  await page.check('#scope')
  assert.equal(await page.locator('#hits li').count(),0)
  await page.uncheck('#scope')
  await page.click('#hits a')
  assert.equal(page.url(),url(files[2])+'#op-measure')
  const copies=()=>page.evaluate(()=>window.copies)
  assert.deepEqual(await copies(),[])
  const b=page.locator('#op-measure button')
  await b.focus()
  await page.keyboard.press('Enter')
  assert.deepEqual(await copies(),['=ABS(B1-A1)'])
  await page.keyboard.press('j')
  assert.equal(await page.evaluate(()=>location.hash),'#op-mirror')
  await page.keyboard.press('r')
  assert.equal(await page.evaluate(()=>location.hash),'#op-measure')
  await page.keyboard.press('g')
  assert.match(await page.innerText('#context-body'),/支点位置/)
  await page.keyboard.press('Escape')
  await page.clock.install()
  await page.clock.pauseAt(new Date(Date.now()+1200))
  await page.locator('#dwell').check()
  const line=page.locator('#op-measure code')
  await line.scrollIntoViewIfNeeded()
  await page.clock.runFor(80)
  await line.hover()
  await page.clock.runFor(549)
  assert.equal((await copies()).length,1)
  await page.clock.runFor(2)
  assert.equal((await copies()).length,2)
  await page.mouse.move(8,20)
  await line.hover()
  await page.clock.runFor(200)
  await page.mouse.move(8,20)
  await page.clock.runFor(600)
  assert.equal((await copies()).length,2)
  await page.evaluate(()=>window.deny=true)
  await page.click('#op-balance button')
  assert.match(await page.innerText('#notice'),/手动/)
  assert.equal((await copies()).length,2)
  await page.evaluate(()=>{window.deny=false;window.blocked=true})
  await page.click('#op-balance button')
  await page.click('#op-solve button')
  await page.evaluate(()=>{window.blocked=false;window.unblock()})
  assert.deepEqual((await copies()).slice(-2),['=A3*B3-C3*D3','=A3*B3/C3'])
  await page.keyboard.press('r')
  assert.equal(await page.evaluate(()=>location.hash),'#op-solve')
  await page.clock.resume()
  await page.keyboard.press('?')
  assert.ok(await page.isVisible('#help'))
  await page.keyboard.press('Escape')
  await page.goto(url(files[1]))
  await page.locator('summary').first().click()
  assert.match(await page.innerText('details[open]'),/手指在支点左侧/)
  await page.goto(url(files[0]))
  await page.locator('[data-jj-figure=demo-lever] [data-pose]').last().click()
  assert.match(await page.innerText('[data-jj-figure=demo-lever] .jf-value'),/右端下沉/)
  assert.deepEqual(errors,[])
  await ctx.close()
  const off=await browser.newPage({javaScriptEnabled:false,offline:true})
  for(const f of files){
   await off.goto(url(f))
   assert.equal(await off.locator('article:visible').count(),2)
   assert.equal(await off.locator('.interactive:visible').count(),0)
  }
  console.log(JSON.stringify({viewports:checks,offline:3,keyboard:true,delayedClipboard:'stub',fallback:true,errors}))
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
