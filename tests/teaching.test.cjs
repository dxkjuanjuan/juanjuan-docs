const {test}=require('node:test')
const assert=require('node:assert/strict')
const path=require('node:path'),fs=require('node:fs')
const base=fs.existsSync(path.join(__dirname,'../SKILL.md'))?'..':'../skills/juanjuan-docs'
const script=path.resolve(__dirname,base,'scripts/teaching.cjs')
const browser=process.env.TEACHING_BROWSER
const plan={units:[{target:'unit',question:'换一个水箱还会算吗？',chain:['水位变化','每分钟','相乘','只开半分钟'],figures:[{caption:'图一',before:'先看纵轴',after:'上升两格',minWidth:260}]}]}
const doc='<!doctype html><meta charset=utf-8><style>body{margin:auto;max-width:600px}img{width:100%}figure{margin:0}</style><main><section id=unit><p>水位变化表示两次读数的差</p><p>每分钟上升两格</p><p>先看纵轴从哪里开始</p><figure><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=" alt="刻度"><figcaption>图一 水位</figcaption></figure><p>上升两格</p><p>把每分钟的增量与分钟数相乘</p><p>只开半分钟时</p></section></main>'
test('可见的答案抢在问题前面，或把答案写进题面',async()=>{
 const {inspect}=require(script)
 const withCheck={units:[{...plan.units[0],prompts:[{ask:'该加多少',spoilers:['四格']}]}]}
 const check=async body=>(await inspect(body,withCheck,browser)).issues.map(x=>x.code)
 const task=doc.replace('</section>','<details><summary>该加多少</summary><p>四格</p></details></section>')
 assert.ok((await check(task.replace('<p>水位','<p>四格。水位'))).includes('early_answer'))
 assert.ok((await check(task.replace('该加多少','四格，该加多少'))).includes('early_answer'))
 assert.ok((await check(doc)).includes('missing_prompt'))
 assert.deepEqual(await check(task),[])
})
async function review(body){
 const {inspect}=require(script)
 return (await inspect(body,plan,browser)).issues.map(x=>x.code)
}
test('完整讲解仍待读者验证，删推理、把图移到文末、藏起解释和缩成小图均被发现',async()=>{
 assert.ok(fs.existsSync(script),'缺少实际渲染的讲解检查')
 const {inspect}=require(script)
 const report=await inspect(doc,plan,browser)
 assert.deepEqual(report.issues,[])
 assert.equal(report.status,'reader_required')
 const omitted=await inspect(doc,{units:[{...plan.units[0],figures:[]}]},browser)
 assert.ok(omitted.issues.some(x=>x.code==='unplanned_figure'))
 const drawing=doc.replace(/<img [^>]*>/,'<div role="img" aria-label="水位刻度图">水面 ━━━ 3m</div>')
 assert.deepEqual(await review(drawing),[])
 assert.ok((await review(doc.replace('相乘','计算'))).includes('missing_step'))
 assert.ok((await review(doc.replace('<p>上升两格','<p hidden>上升两格'))).includes('missing_reading'))
 assert.ok((await review(doc.replace('<img ','<img style="width:90px" '))).includes('small_figure'))
 const image=doc.match(/<figure>.*?<\/figure>/)[0]
 assert.ok((await review(doc.replace(image,'').replace('</section>',image+'</section>'))).includes('missing_reading'))
})
test('空计划不能通过验收',async()=>{const {inspect}=require(script);await assert.rejects(inspect(doc,{units:[]},browser),/units/)})
