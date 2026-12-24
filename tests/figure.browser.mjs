import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {readFileSync,existsSync} from 'node:fs'
const {chromium}=createRequire(import.meta.url)('playwright')
const base=new URL(existsSync(new URL('../SKILL.md',import.meta.url))?'../':'../skills/juanjuan-docs/',import.meta.url)
const spec=k=>JSON.parse(readFileSync(new URL('assets/figures/'+k+'.json',base),'utf8'))
const {render}=await import(new URL('scripts/figure/render.mjs',base))
const fixtures=['switch','ratio','scale','bundle'].map(k=>render(spec(k)))
const pageHtml='<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+fixtures[0].css+'</style></head><body>'+fixtures.map(x=>x.fragment).join('')+'<script>'+fixtures[0].js+'</script></body></html>'

test('一页多台，键盘与触控改变真实图元。首帧和投影轴标签与算例一致',async t=>{
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>browser.close())
 const page=await browser.newPage({offline:true,hasTouch:true,reducedMotion:'reduce'})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.setContent(pageHtml)
 const [net,ratio,scale,bundle]=await page.locator('.jj-fig').all()
 const lights=x=>x.locator('[data-on="1"]').evaluateAll(list=>list.map(el=>el.dataset.bulb).sort())
 const tap=(x,n)=>x.locator('[data-pose]').nth(n).tap()
 assert.deepEqual(await lights(net),['1-1','2-2','2-3'])
 await tap(net,1)
 assert.deepEqual(await lights(net),['1-2','2-1'])
 await net.locator('button').nth(1).press('ArrowRight')
 assert.deepEqual(await lights(net),['1-1','2-2'])
 await net.locator('button').nth(2).press('Home')
 assert.deepEqual(await lights(net),['1-1','2-2','2-3'])
 await tap(bundle,1)
 assert.deepEqual(await lights(bundle),['1-2','1-3','2-2','2-3'])
 await tap(bundle,3)
 assert.deepEqual(await lights(bundle),[])
 assert.deepEqual(await lights(net),['1-1','2-2','2-3'])
 const matrix=x=>x.locator('[data-slide]').evaluate(s=>new DOMMatrix(getComputedStyle(s).transform).e)
 const r0=await matrix(ratio)
 assert.ok(r0>0)
 await tap(ratio,2)
 assert.ok(Math.abs((await matrix(ratio))/r0-.75)<.0001)
 assert.match(await ratio.locator('.jf-value').textContent(),/67.5%/)
 assert.match(await ratio.locator('.jf-object').getAttribute('aria-label'),/67.5%/)
 const start=await matrix(scale)
 await tap(scale,1)
 assert.ok(Math.abs((await matrix(scale))/start-4)<.0001)
 for(const width of [1440,790,390,320]){
   await page.setViewportSize({width,height:860})
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
   await net.locator('.jf-zoom').click()
   assert.ok(await net.locator('.jf-window').evaluate(box=>box.clientWidth<box.scrollWidth))
   await net.locator('.jf-zoom').click()
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
 }
 assert.deepEqual(errors,[])
 assert.ok((await ratio.locator('svg text').allTextContents()).includes('100%'))
 assert.ok((await scale.locator('svg text').allTextContents()).includes('-20'))
})
test('窄屏跨越多行时，焦点随 End 和 Home 移入可见区域',async t=>{
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>browser.close())
 const page=await browser.newPage({offline:true,viewport:{width:320,height:600}})
 const rows=Array.from({length:24},(_,i)=>({name:'第 '+(i+1)+' 组独立的完整资料记录',value:i}))
 await page.setContent(render({...spec('scale'),rows}).html)
 const buttons=page.locator('[data-pose]')
 await buttons.first().focus()
 for(const key of ['End','Home']){
   await page.keyboard.press(key)
   const target=key==='End'?buttons.last():buttons.first()
   const box=await target.boundingBox()
   assert.equal(await target.getAttribute('aria-pressed'),'true')
   assert.ok(box.y>=0 && box.y+box.height<=601)
 }
 await page.locator('.jf-zoom').click()
 const windowBox=await page.locator('.jf-window').boundingBox()
 assert.ok(windowBox.y<600&&windowBox.y+windowBox.height>0)
 assert.ok(await page.locator('.jf-window').evaluate(n=>n===document.activeElement))
})
test('长单位与门槛标题没有相交，切换后数值稳定',async t=>{
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>browser.close())
 const page=await browser.newPage({offline:true})
 await page.setContent(render({...spec('threshold'),unit:'毫克每立方米',min:1e9,max:2e9,threshold:1799000000,
    rows:[{name:'西点',value:1722000000},{name:'东点',value:1876000000}]}).html)
 const spans=await page.locator('svg text').evaluateAll(nodes=>nodes.map(n=>{const {x,y,width,height}=n.getBBox();return [x,y,x+width,y+height]}))
 for(const [i,a] of spans.entries())for(const b of spans.slice(i+1))assert.ok(a[0]>=b[2]||b[0]>=a[2]||a[1]>=b[3]||b[1]>=a[3])
 await page.locator('[data-pose]').last().click()
 assert.match(await page.locator('.jf-value').innerText(),/1799000000/)
})
test('无脚本离线保留完整表格、出处和初态，打印不依赖按钮',async t=>{
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>browser.close())
 const page=await browser.newPage({offline:true,javaScriptEnabled:false,viewport:{width:320,height:800}})
 await page.setContent(pageHtml)
 for(const media of ['screen','print']){
   await page.emulateMedia({media})
   for (const box of await page.locator('.jj-fig').all()){
     for(const el of ['.jf-rows','.jf-source','svg','.jf-limit'])assert.ok(await box.locator(el).isVisible())
     assert.equal(await box.locator('.jf-controls').isVisible(),false)
   }
   assert.equal(await page.locator('.jf-rows tbody tr:visible').count(),12)
 }
})
