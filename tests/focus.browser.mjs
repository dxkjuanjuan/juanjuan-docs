import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {readFileSync,existsSync} from 'node:fs'
import {spawnSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
const {chromium}=createRequire(import.meta.url)('playwright')
const base=new URL(existsSync(new URL('../SKILL.md',import.meta.url))?'../':'../skills/juanjuan-docs/',import.meta.url)
const asset=ext=>readFileSync(new URL('assets/review/focus.'+ext,base),'utf8')
function fixture(){
  const src=String.raw`
import base64,sys
from hashlib import sha256
from io import BytesIO
from PIL import Image
from focus import frame
buf=BytesIO()
Image.new("RGB",(1024,840),"white").save(buf,"PNG")
raw=buf.getvalue()
for i,box in enumerate(([820,650,200,170],[10,0,680,122])):
    spec=dict(key=f"frame{i}",box=box,title=f"Test {i}",question="Which reading?",
        source="Sample",explanation="Read 12 on the left.",alt="Pointer at 12",sha256=sha256(raw).hexdigest())
    print(frame(raw,spec))`
  const run=spawnSync(process.env.PYTHON||'python',['-B','-c',src],{
    cwd:fileURLToPath(new URL('scripts/',base)),encoding:'utf8',env:{...process.env,PYTHONIOENCODING:'utf-8'}})
  assert.equal(run.status,0,run.stderr)
  return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>body{margin:16px}img{max-width:100%}'+
    asset('css')+'</style></head><body>'+run.stdout+'<script>'+asset('js')+'</script></body></html>'
}
for(const width of [320,1280]){
  test('选区位置、放大、焦点与键盘返回 '+width,async t=>{
    const html=fixture()
    const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
    t.after(()=>b.close())
    const p=await b.newPage({offline:true,viewport:{width,height:650},hasTouch:true})
    const errors=[]
    p.on('pageerror',e=>errors.push(String(e)))
    p.setDefaultTimeout(2200)
    await p.setContent(html)
    const a=s=>p.locator(s)
    for(let i=0;i<2;i++){
      const f=a('.jj-frame').nth(i)
      assert.ok(await f.evaluate(el=>{
        const q=el.querySelector('.jj-window').getBoundingClientRect(),r=el.querySelector('img').getBoundingClientRect()
        const [x,y,w,h]=el.dataset.window.split(',').map(Number)
        return Math.abs(q.y-r.y-y*q.height/h)<0.2&&Math.abs(q.x-r.x-x*q.width/w)<0.2&&
          Math.abs(r.width-1024*q.width/w)<0.2&&q.height>0&&document.body.scrollWidth<=innerWidth
      }))
      assert.ok(await f.locator('figcaption span').evaluate(el=>parseFloat(getComputedStyle(el).fontSize)>=13),
        'source must stay legible even inside the smaller caption')
      const open=f.locator('[data-open-frame]')
      if(i===0)await open.tap()
      else await open.press('Enter')
      const dlg=a('dialog.jj-zoom[open]')
      await dlg.waitFor()
      assert.ok(await dlg.evaluate(d=>d.contains(document.activeElement)))
      assert.ok(await dlg.locator('.jj-mark').evaluate(mark=>{
        const r=mark.getBoundingClientRect(),s=mark.closest('.jj-pan').getBoundingClientRect()
        return r.left<s.right&&r.right>s.left&&r.top<s.bottom&&r.bottom>s.top
      }))
      await dlg.locator('summary').click()
      assert.ok((await dlg.innerText()).includes('Read 12 on the left.'))
      assert.ok(await dlg.locator('img').evaluate(img=>{
        const target = document.getElementById(img.getAttribute('aria-describedby'))
        return target && img.closest('dialog').contains(target) && target.textContent.includes('Read 12 on the left.')
      }))
      await dlg.locator('summary').click()
      const before=(await dlg.locator('img').boundingBox()).width
      await dlg.locator('[data-grow]').click()
      const after=(await dlg.locator('img').boundingBox()).width
      assert.ok(after>before)
      const grow=dlg.locator('[data-grow]')
      for(let j=0;j<12 && await grow.isEnabled();j++)await grow.press('Enter')
      assert.ok(await grow.isDisabled())
      assert.ok(await dlg.locator('.jj-pan').evaluate(el=>el===document.activeElement))
      await dlg.locator('[data-fit]').click()
      assert.ok(await dlg.locator('.jj-pan').evaluate(p=>p.scrollWidth<=p.clientWidth+1&&p.scrollHeight<=p.clientHeight+1))
      if(i===0)await p.keyboard.press('Escape')
      else await dlg.locator('[data-shut]').click()
      await dlg.waitFor({state:'hidden'})
      assert.ok(await open.evaluate(o=>o===document.activeElement))
    }
    await p.emulateMedia({media:'print'})
    assert.equal(await a('[data-open-frame]:visible').count(),0)
    assert.equal(await a('[data-readout]:visible').count(),2)
    assert.deepEqual(errors,[])
  })
}

test('四角局部放大与转屏时保留用户选择的读数',async t=>{
 const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>b.close())
 const p=await b.newPage({offline:true,viewport:{width:1280,height:650}})
 p.setDefaultTimeout(2300)
 await p.setContent(fixture())
 const a=s=>p.locator(s).first()
 const pan=a('.jj-pan')
 for (const [x,y] of [[940,730],[1,2],[940,3],[1,730]]) {
   await a('.jj-frame').evaluate((el,box)=>{el.dataset.window=box.join(',')},[x,y,80,90])
   await a('[data-open-frame]').click()
   for(let i=0;i<2;i++){
     await a('[data-grow]').click()
     assert.ok(await pan.evaluate(el=>{
       const r=el.querySelector('.jj-mark').getBoundingClientRect()
       const view=el.getBoundingClientRect(),mx=r.x+r.width/2,my=r.y+r.height/2
       return mx>view.x&&mx<view.x+el.clientWidth&&my>view.y&&my<view.y+el.clientHeight
     }),[x,y].join(','))
   }
   await p.keyboard.press('Escape')
 }
 await p.setViewportSize({width:390,height:760})
 await a('[data-open-frame]').click()
 await pan.evaluate(el=>{el.scrollTop=180;el.scrollLeft=408})
 await p.keyboard.press('ArrowRight')
 const center=()=>pan.evaluate(el=>{
   const a=el.getBoundingClientRect(),r=el.querySelector('img').getBoundingClientRect()
   return [(a.left+el.clientWidth/2-r.left)/r.width,(a.top+el.clientHeight/2-r.top)/r.height]
 })
 await p.waitForTimeout(120)
 const [x,y]=await center()
 await p.setViewportSize({width:780,height:390})
 await p.waitForTimeout(140)
 const [u,v]=await center()
 assert.ok(Math.abs(x-u)<.012&&Math.abs(y-v)<.012,JSON.stringify({x,y,u,v}))
})
test('改变章节时弹窗不抢回焦点',async t=>{
 const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>b.close())
 const p=await b.newPage({offline:true})
 await p.setContent(fixture().replace('<body>', '<body><h1 id="reading" tabindex="-1">Continue</h1><script>window.addEventListener("hashchange",()=>document.querySelector("h1").focus())</script>'))
 await p.locator('[data-open-frame]').first().click()
 await p.evaluate(()=>{location.hash='reading'})
 await p.locator('dialog').waitFor({state:'hidden',timeout:1500})
 await p.waitForTimeout(80)
 assert.equal(await p.evaluate(()=>document.activeElement.id),'reading')
})

test('讲义只接受已登记的局部读图，同时查进入页面的图像、视窗和解读',async()=>{
 const {inspect}=createRequire(import.meta.url)(fileURLToPath(new URL('scripts/teaching.cjs',base)))
 const concept={term:'平均速度',definition:'平均速度等于位移与对应时间间隔的比值。',authority:'力学测试教材 第2版',locator:'第14页',form:'中文释义',plain:'看起点到终点的变化，除以经历的时间。',event:'教学示例，向东走十米再返回原点，位移为零，所以平均速度为零。'}
 const intro='<div data-core="平均速度"><p data-part="definition">'+concept.definition+'</p><p data-part="source">中文释义　力学测试教材 第2版　第14页</p><p data-part="plain">'+concept.plain+'</p><p data-part="event">'+concept.event+'</p></div>'
 const html=fixture().replace('<body>','<body><main><section id="unit">'+intro+'<p>看表头</p><p>再看指针</p>').replace('<script>', '</section></main><script>')
 const digest=html.match(/data-digest="([^"]+)"/)[1]
 const figures=[[820,650,200,170],[10,0,680,122]].map((box,i)=>({
   caption:'Test '+i,before:'Which reading?',after:'Read 12 on the left.',minWidth:270,focus:{alt:'Pointer at 12',source:'Sample',key:'frame'+i,box,sha256:digest}
 }))
 const plan={units:[{concepts:[concept],target:'unit',question:'读数如何验证？',chain:['看表头','再看指针'],figures}]}
 const check=async(source,config=plan)=>(await inspect(source,config,process.env.TEACHING_BROWSER)).issues.map(i=>i.code)
 assert.deepEqual(await check(html),[])
 const bad=structuredClone(plan)
 bad.units[0].figures[0].focus.box[2]=0
 await assert.rejects(check(html,bad),/focus/)
 for (const [old,replacement,reason] of [
   ['</style>', '.jj-window img{object-fit:contain;object-position:64px 0}</style>', 'focus_geometry'],
   ['<p data-look>','<p hidden data-look>','missing_reading'],
   ['<p data-readout>','<p hidden data-readout>','missing_reading'],
   ['</style>','.jj-window img{left:0!important}</style>','focus_geometry'],
   ['</style>','.jj-frame{height:66px;overflow:hidden}</style>','clipped_figure'],
   ['data-window="820,','data-window="821,','focus_geometry'],
   ['data-focus="frame0"','data-focus="frame1"','focus_source'],
   ['</style>','.jj-window{width:38px!important}</style>','small_figure'],
   ['<p data-look>','<p style="margin-bottom:200vh" data-look>','detached']
 ]) assert.ok((await check(html.replace(old,replacement))).includes(reason),reason)
 // Keep the claimed hash and use a different image in this copy.
 const other=html.replace(/base64,[^"]+/, 'base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
 assert.ok((await check(other)).includes('focus_source'))

 const simultaneous=structuredClone(plan)
 simultaneous.units[0].chain=['Which reading?', 'Read 12 on the left.']
 simultaneous.units[0].figures[1].caption='Test 01'
 const collision=html.replaceAll('Test 1','Test 01')
 assert.deepEqual(await check(collision,simultaneous),[])
 for (const [from,to,reason] of [
   ['</style>', '.jj-window img{object-fit:none;object-position:left top}</style>', 'focus_geometry'],
   ['</style>', '.jj-window img{scale:-1 1}</style>', 'focus_geometry'],
   ['Read 12 on the left.', 'Read 120 on the left.', 'missing_reading'],
   ['Read 12 on the left.', 'Do not Read 12 on the left.', 'missing_reading'],
   ['<p data-readout>', '<p style="white-space:nowrap;overflow:hidden;width:8px" data-readout>', 'text_overflow'],
   ['<span>Sample</span>', '<span>Other</span>', 'focus_note'],
   ['alt="Pointer at 12"', 'alt="Pointer at 21"', 'focus_note'],
   ['<strong>Test 0</strong>', '<strong>Test 01</strong>', 'focus_note']
 ]) assert.ok((await check(html.replace(from,to))).includes(reason),reason+' '+to)

 assert.deepEqual(await check(html.replace('</style>', '.jj-window img{object-fit:contain}</style>')),[])
 const mixed=structuredClone(plan)
 mixed.units[0].figures.unshift({caption:'Test',before:'开始观察',after:'继续对照',minWidth:180})
 const inline='<p>开始观察</p><figure><svg width="200" height="100" viewBox="0 0 200 100"><rect width="200" height="100"/></svg><figcaption>Test</figcaption></figure><p>继续对照</p>'
 assert.deepEqual(await check(html.replace('<figure class',inline+'<figure class'),mixed),[])
 for(const [from,to,reason] of [
   ['</style>', '.jj-window img{filter:opacity(0)}</style>', 'focus_geometry'],
   ['</style>', '.jj-frame span{white-space:nowrap;overflow:hidden;width:8px}</style>', 'focus_note'],
   ['</figure>', '<p data-readout>Read 120</p></figure>', 'focus_structure'],
   ['<p data-look>', '<p data-look>Other</p><p data-look>', 'focus_structure']
 ]) assert.ok((await check(html.replace(from,to))).includes(reason),reason+' '+to)


})
