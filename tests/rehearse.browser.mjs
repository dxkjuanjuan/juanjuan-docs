import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {readFileSync,existsSync} from 'node:fs'
const {chromium}=createRequire(import.meta.url)('playwright')
const base=new URL(existsSync(new URL('../SKILL.md',import.meta.url))?'../':'../skills/juanjuan-docs/',import.meta.url)
const asset=name=>readFileSync(new URL('assets/review/rehearse.'+name,base),'utf8')
const practice=(question,attrs='')=>{
 const task=(name,s)=>'<details data-'+name+'><summary '+(name==='recall'?attrs:'')+'>'+s+'</summary><p data-answer>3<sup>2</sup></p><p data-why>CO<sub>2</sub></p><p data-check>2<br>4</p></details>'
 return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>'+asset('css')+
  '</style></head><body><article id="one" data-study="第 1 课">'+task('recall',question)+task('variant','2<sup>3</sup> 换算')+
  '</article><button data-practice-start hidden>练习</button><dialog data-practice-panel><div data-deck></div>'+
  '<button data-next>换题</button></dialog><script>'+asset('js')+'</script></body></html>'
}
test('上标、下标与换行不粘连，先作答再查看，关闭后能继续',async t=>{
 const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>b.close())
 const p=await b.newPage({offline:true,hasTouch:true,viewport:{width:320,height:780}})
 p.setDefaultTimeout(1700)
 await p.setContent(practice('3<sup>2</sup> 怎么写？'))
 const a=s=>p.locator(s)
 await a('[data-practice-start]').tap()
 assert.equal(await a('.rp-question').innerText(),'3^(2) 怎么写？')
 await p.keyboard.press('Escape')
 await a('[data-practice-start]').tap()
 assert.equal(await a('.rp-question').innerText(),'3^(2) 怎么写？')
 assert.ok(!await a('.rp-feedback').isVisible())
 await a('.rp-reveal').press('Enter')
 assert.equal(await a('.rp-feedback h3').innerText(),'3^(2)')
 assert.equal(await a('.rp-feedback > p').first().innerText(),'CO_(2)')
 assert.equal(await a('.rp-check').innerText(),'2\n4')
 await a('.rp-again').tap()
 await a('[data-next]').tap()
 assert.equal(await a('.rp-question').innerText(),'2^(3) 换算')
 assert.ok(!await a('.rp-feedback').isVisible())
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),320)
})
test('复杂题缺少等价文字保留静态原题，提供明确转写后可以抽题',async t=>{
 const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
 t.after(()=>b.close())
 for(const q of ['看图 <svg></svg>', '求值 <math><mi>x</mi></math>', 'x <span hidden>解答</span>', '选择 <input>']){
  const p=await b.newPage({offline:true})
  await p.setContent(practice(q))
  assert.equal(await p.locator('[data-practice-start]').isVisible(),false)
  assert.equal(await p.locator('details summary').count(),2)
  await p.close()
 }
 const p=await b.newPage({offline:true})
 p.setDefaultTimeout(2000)
 await p.setContent(practice('看图 <svg></svg>','data-practice-text="三边长度为 3、4、5，最长边多长？"'))
 await p.locator('[data-practice-start]').click()
 assert.equal(await p.locator('.rp-question').innerText(),'三边长度为 3、4、5，最长边多长？')
})
