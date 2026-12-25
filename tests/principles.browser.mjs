import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {readFileSync,existsSync} from 'node:fs'
const {chromium}=createRequire(import.meta.url)('playwright')
const base=new URL(existsSync(new URL('../SKILL.md',import.meta.url))?'../':'../skills/juanjuan-docs/',import.meta.url)
const spec=k=>JSON.parse(readFileSync(new URL('assets/figures/'+k+'.json',base),'utf8'))
const {render}=await import(new URL('scripts/figure/render.mjs',base))

import {mkdirSync} from 'node:fs'
import {join} from 'node:path'
test('新模型真实切换可见图元、读数、表格与标签，极窄窗口和键盘可以还原',async t=>{
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>browser.close())
 const page=await browser.newPage({offline:true,hasTouch:true,reducedMotion:'reduce'})
 const errors=[],out=process.env.SERIES_SCREENS
 if(out)mkdirSync(out,{recursive:true})
 page.on('pageerror',e=>errors.push(e.message))
 let seen=0
 for(const [k,kind] of ['lever','divider','slope','sampling','router'].entries()){
   const {html,report}=render(spec(kind),{dark:k%2===0})
   await page.setViewportSize({width:1080,height:950})
   await page.setContent(html)
   const buttons=page.locator('[data-pose]'),svg=page.locator('svg.jf-object')
   for(const [index,s] of report.states.entries()){
     await buttons.nth(index).tap()
     assert.ok((await page.innerText('.jf-value')).includes(s.readout))
     assert.equal(await page.innerText('.jf-explain'),s.explanation)
     assert.equal(await buttons.nth(index).getAttribute('aria-pressed'),'true')
     if(kind==='router'){
       const lit=await page.locator('[data-on="1"]').evaluateAll(nodes=>nodes.map(n=>n.dataset.bulb))
       assert.deepEqual(lit,[['2-1'],['2-2'],['2-3'],[]][index])
     } else{
       assert.equal(await page.locator('[data-scene]:visible').count(),1)
       assert.equal(await page.locator('[data-scene]:visible').getAttribute('data-scene'),String(index))
       const issues=await svg.evaluate(svg=>{
         const frame=svg.getBoundingClientRect()
         const items=[...svg.querySelectorAll('text')].map(el=>[el.textContent,el.getBoundingClientRect()]).filter(([,b])=>b.height)
         const bad=[]
         for(const [i,[text,b]] of items.entries()){
          if(b.x<frame.left-1||b.y<frame.top-1||b.right>frame.right+1||b.bottom>frame.bottom+1)bad.push('outside '+text)
          for(const [s,r] of items.slice(0,i))
           if(Math.min(b.right,r.right)-Math.max(b.x,r.x)>2&&Math.min(b.bottom,r.bottom)-Math.max(b.y,r.y)>2)
             bad.push(text+' vs '+s)
         }
         return bad
       })
       assert.deepEqual(issues,[],kind+' '+index+': '+issues)
     }
     if(out&&index===1)await svg.screenshot({path:join(out,kind+'.png')})
     seen++
   }
   await buttons.last().press('Home')
   assert.equal(await page.locator('.jj-fig').getAttribute('data-position'),'0')
   await page.setViewportSize({width:320,height:704})
   await page.tap('.jf-zoom')
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelector('.jf-window').scrollWidth>=779),true)
   await page.tap('.jf-zoom')
   assert.equal(await page.locator('.jf-rows tbody tr').count(),report.states.length)
 }
 assert.equal(seen,18)
 assert.deepEqual(errors,[])
})
