const {test}=require('node:test')
const assert=require('node:assert/strict')
const path=require('node:path'),fs=require('node:fs')
const base=fs.existsSync(path.join(__dirname,'../SKILL.md'))?'..':'../skills/juanjuan-docs'
const script=path.resolve(__dirname,base,'scripts/teaching.cjs')
const browser=process.env.TEACHING_BROWSER
const baseConcept={term:'平均速度',definition:'平均速度等于位移与对应时间间隔的比值。',authority:'力学测试教材 第2版',locator:'第14页',form:'中文释义',plain:'看起点到终点的变化，除以经历的时间。',event:'教学示例，向东走十米再返回原点，位移为零，所以平均速度为零。'}
const intro='<div data-core="平均速度"><p data-part="definition">'+baseConcept.definition+'</p><p data-part="source">中文释义　力学测试教材 第2版　第14页</p><p data-part="plain">'+baseConcept.plain+'</p><p data-part="event">'+baseConcept.event+'</p></div>'
test('核心知识逐项验收，不能借用别处出处、藏起事例或把解释写在定义之前',async()=>{
 const {inspect}=require(script)
 const check=async body=>(await inspect(body,plan,browser)).issues.map(x=>x.code)
 await assert.rejects(inspect(doc,{units:plan.units.map(u=>({...u,concepts:[]}))},browser),/concept/)
 for (const change of [{locator:'参考资料'},{authority:'待核实'},{plain:baseConcept.definition},{form:'原创'}]){
   await assert.rejects(inspect(doc,{units:[{...plan.units[0],concepts:[{...baseConcept,...change}]}]},browser),/concept/)
 }
 assert.deepEqual(await check(doc),[])
 const linked={units:[{...plan.units[0],concepts:[{...baseConcept,url:'https://example.org/test'}]}]}
 const linkedDoc=doc.replace('第14页','<a href="https://example.org/test">第14页</a>')
 assert.deepEqual((await inspect(linkedDoc,linked,browser)).issues,[])
 for (const body of [doc,linkedDoc.replace('/test','/other'),linkedDoc.replace('<a href','<a style="opacity:0" href')])
   assert.ok((await inspect(body,linked,browser)).issues.some(x=>x.code==='core_source'))
 assert.ok((await check(doc.replace('第14页','第16页')+'<p>第14页</p>')).includes('core_source'))
 assert.ok((await check(doc.replace('data-part="event"','hidden data-part="event"'))).includes('core_event'))
 assert.ok((await check(doc.replace('位移与','路程与'))).includes('core_definition'))
 assert.ok((await check(doc.replace(intro,'<p>'+baseConcept.plain+'</p>'+intro))).includes('core_order'))
 assert.ok((await check(doc.replace(intro,intro+'<div data-core="漏项"></div>'))).includes('unplanned_core'))
})
const plan={units:[{concepts:[baseConcept],target:'unit',question:'换一个水箱还会算吗？',chain:['水位变化','每分钟','相乘','只开半分钟'],figures:[{caption:'图一',before:'先看纵轴',after:'上升两格',minWidth:260}]}]}
const doc='<!doctype html><meta charset=utf-8><style>body{margin:auto;max-width:600px}img{width:100%}figure{margin:0}</style><main><section id=unit>'+intro+'<p>水位变化表示两次读数的差</p><p>每分钟上升两格</p><p>先看纵轴从哪里开始</p><figure><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=" alt="刻度"><figcaption>图一 水位</figcaption></figure><p>上升两格</p><p>把每分钟的增量与分钟数相乘</p><p>只开半分钟时</p></section></main>'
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
test('先说明要解决的判断和计量基础，再首次计算并把结果用于决策',async()=>{
 const {inspect}=require(script)
 const transition={need:'水会溢出吗',basics:['剩余空间','每分钟上升两格'],use:'两格乘三分钟',result:'应该提前关阀'}
 const study={units:[{...plan.units[0],bridges:[transition]}]}
 const check=async body=>(await inspect(body,study,browser)).issues.map(x=>x.code)
 const page=doc.replace('<p>水位变化','<p>水会溢出吗</p><p>读出剩余空间</p><p>水位变化')
   .replace('</section>','<p>两格乘三分钟</p><p>应该提前关阀</p></section>')
 assert.deepEqual(await check(page),[])
 assert.ok((await check(page.replace('读出剩余空间','略'))).includes('missing_basis'))
 assert.ok((await check(page.replace('<p>读出剩余空间</p>','<details><summary>提示</summary><p>读出剩余空间</p></details>'))).includes('missing_basis'))
 assert.ok((await check(page.replace('<p>水会','<p>两格乘三分钟</p><p>水会'))).includes('premature_use'))
 assert.ok((await check(page.replace('水会溢出吗','试算'))).includes('missing_need'))
 assert.ok((await check(page.replace('应该提前关阀','得六格'))).includes('missing_decision'))
 await assert.rejects(inspect(page,{units:[{...study.units[0],bridges:[{...transition,basics:[]}]}]},browser),/bridge/)
})
test('章节依赖按读者看到的顺序检查，跨节回顾必须早于首次应用',async()=>{
 const {inspect}=require(script)
 const start='<section id="base">'+intro.replaceAll('平均速度','平均速率')+'<p>从刻度读出水位</p><p>刻度每格一升</p></section>'
 const a={concepts:[{...baseConcept,term:'平均速率',definition:baseConcept.definition.replace('平均速度','平均速率'),event:baseConcept.event.replace('平均速度','平均速率')}],target:'base',question:'刻度怎么读',chain:['读出水位','每格一升'],figures:[]}
 const b={...plan.units[0],depends:[{from:'base',taught:'每格一升',recall:'沿用刻度',use:'每分钟上升'}]}
 const page=doc.replace('<main>','<main>'+start).replace('<p>每分钟','<p>沿用刻度</p><p>每分钟')
 const inspectBoth=async html=>(await inspect(html,{units:[b,a]},browser)).issues.map(x=>x.code)
 assert.deepEqual(await inspectBoth(page),[])
 assert.ok((await inspectBoth(page.replace(start,'').replace('</main>',start+'</main>'))).includes('late_prerequisite'))
 assert.ok((await inspectBoth(page.replace('沿用刻度','另起一题'))).includes('missing_recall'))
 assert.ok((await inspectBoth(page.replace('<p>水位变化','<p>每分钟上升</p><p>水位变化'))).includes('missing_recall'))
 await assert.rejects(inspect(page,{units:[b]},browser),/depends/)
})
test('要求读者比较两处原图时，同一张图放两次不能通过',async()=>{
 const {inspect}=require(script)
 const pair={units:[{...plan.units[0],figures:[{...plan.units[0].figures[0],pair:true}]}]}
 const img=doc.match(/<img [^>]*>/)[0]
 const codes=async src=>(await inspect(src,pair,browser)).issues.map(x=>x.code)
 assert.ok((await codes(doc)).includes('missing_pair'))
 assert.ok((await codes(doc.replace(img,img+img))).includes('missing_pair'))
 const other='<img alt="水位二" src="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%2212%22 height=%2212%22/%3E">'
 assert.deepEqual(await codes(doc.replace(img,img+other)),[])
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
