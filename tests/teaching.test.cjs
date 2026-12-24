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

test('课堂检查不能拿摘要充当定义来源，也不能用只有标题的练习冒充可解的变式',async()=>{
 const {inspect}=require(script)
 for(const weak of [{locator:'截图见附件'},{authority:'夸克 AI 总结.docx'},{locator:'小节 待核实'},{url:'https://user:pass@test.invalid/' }]){
   await assert.rejects(inspect(doc,{units:[{...plan.units[0],concepts:[{...baseConcept,...weak}]}]},browser),/concept/)
 }
 const before=doc.replace('section id=unit','section id=unit data-course').replace('<img ','<img data-frame="unit-f1" ').replace('图一 水位','图一 水位 00:00:02')
 const note={id:'unit-n1',quote:'都能装满',basis:'平均速度',paragraph:5,verdict:'补充条件',reason:'需要保持进水速度恒定'}
 const material={frames:[{id:'unit-f1',stamp:'00:00:02'}],notes:[note]}
 const trace='<div data-note="unit-n1" data-basis="平均速度">AI 总结 第5段 都能装满 补充条件 <span>需要保持进水速度恒定</span></div>'
 const transfer={answer:'水位只升一格',why:'时间缩短一半',verify:'用相邻刻度读差'}
 const ask='<details data-exercise><summary>换一个水箱还会算吗？</summary><p>水位只升一格，时间缩短一半。</p><p>用相邻刻度读差。</p></details>'
 const page=before.replace('</section>',trace+ask+'</section>')
 const u={...plan.units[0],material,transfer,figures:[{...plan.units[0].figures[0],frameIds:['unit-f1']}],bridges:[{need:'水位变化',basics:['每分钟'],use:'相乘',result:'只开半分钟'}]}
 const check=async (body,unit=u)=>(await inspect(body,{mode:'course',units:[unit]},browser)).issues.map(x=>x.code)
 for(const bad of [{figures:[]},{bridges:undefined},{material:undefined},{transfer:undefined}]){
   await assert.rejects(check(page,{...u,...bad}),/course/i)
 }
 assert.deepEqual(await check(page),[])
 assert.ok((await review(page)).includes('course_plan_required'))
 assert.ok((await check(page.replace('00:00:02','00:00:09'))).includes('course_frame'))
 assert.ok((await check(page.replace('00:00:02','00:00:02.150'))).includes('course_frame'))
 await assert.rejects(check(page,{...u,figures:[{...u.figures[0],frameIds:['missing-f1']}]}),/course/i)
 const paired=page.replace(/<img [^>]+>/,m=>m+m.replace('unit-f1','unit-f2')).replace('水位 00:00:02','水位 左 00:00:02 右 00:00:04')
 const pairUnit={...u,material:{...material,frames:[...material.frames,{id:'unit-f2',stamp:'00:00:04'}]},figures:[{...u.figures[0],frameIds:['unit-f1','unit-f2']}]}
 assert.deepEqual(await check(paired,pairUnit),[])
 const reverse=paired.replace('<figure>','<figure style="display:flex;flex-direction:column"><style>img[data-frame="unit-f2"]{order:-1}</style>')
 assert.ok((await check(reverse,pairUnit)).includes('frame_visual_order'))
 const swapped=paired.replace('左 00:00:02 右 00:00:04','左 00:00:04 右 00:00:02')
 assert.ok((await check(swapped,pairUnit)).includes('course_frame'))

 const integrated={...u,material:{...material,notes:[{...note,display:'integrated'}]}}
 assert.deepEqual(await check(page.replace('AI 总结 第5段 都能装满 补充条件 ',''),integrated),[])
 for (const style of ['color:transparent','height:0;display:block;overflow:hidden']) {
   assert.ok((await check(page.replace('<span>需要','<span style="'+style+'">需要'))).includes('course_note'))
 }
 const choice={...u,question:'水位只升一格还是两格？'}
 const listed=page.replace(u.question,choice.question)
 assert.deepEqual(await check(listed,choice),[])
 assert.ok((await check(listed.replace('先看纵轴','正确答案是水位只升一格。先看纵轴'),choice)).includes('early_answer'))
 assert.ok((await check(page.replace('<span>需要','<span style="opacity:0">需要'))).includes('course_note'))
 assert.ok((await check(page.replace(ask,''))).includes('course_question'))
 assert.ok((await check(page.replace('相邻刻度','其他办法'))).includes('course_solution'))
 assert.ok((await check(page.replace('<details data-exercise>','<details data-exercise open>'))).includes('course_question'))
 assert.ok((await check(page.replace('先看纵轴','水位只升一格。先看纵轴'))).includes('early_answer'))
 assert.ok((await check(page.replace('看起点','<span style="font-size:0">看起点</span>'))).includes('core_plain'))
 assert.ok((await check(page.replace('图一 水位','图一 水位').replace('<figure>','<div style="height:1px;overflow:hidden"><figure>').replace('</figure>','</figure></div>'))).includes('clipped_figure'))
})

test('在实际展开、切换、回退后查字号、标签换行、遮挡和资源依赖',async()=>{
 const {interact}=require(path.resolve(path.dirname(script),'runtime.cjs'))
 const content='<meta charset="utf-8"><style>body{margin:12px}#value{display:inline-block}</style>' +
  '<details><summary>读示数</summary><button>切换</button><span id="value">18 / 30</span></details>' +
  '<script>document.querySelector("button").onclick=()=>document.querySelector("#value").textContent="示数已改变"</script>'
 const states=[
  {name:'读数',steps:[{click:'summary'}],expect:[{selector:'#value',contains:'18 / 30',oneLine:true,inView:true}]},
  {name:'改变',steps:[{click:'button'}],expect:[{selector:'#value',contains:'示数已改变',changed:'text'}]},
  {name:'关闭',steps:[{click:'summary'}],expect:[{selector:'summary'}],hidden:['#value']}]
 const check=async (s,sequence=states)=>interact(s,{states:sequence},browser)
 await assert.rejects(check(content,[]),/states/)
 await assert.rejects(check(content,[{name:'空',steps:[],expect:[]}]),/state/)
 const clean=await check(content)
 assert.deepEqual(clean.issues,[])
 assert.equal(clean.status,'reader_required')
 assert.ok(clean.visited.some(x=>x.width===320 && x.name==='改变'))
 const inert=await check(content.replace(/<script>.*<\/script>/,'').replace('18 / 30','18 / 30 示数已改变'),states.slice(0,2))
 assert.ok(inert.issues.some(x=>x.code==='unchanged'))
 const zoom='<div style="width:250px;overflow:auto;"><div id="img" style="height:100px;width:2200px">图示</div></div>'
 const checkZoom=async s=>check(s,[{name:'放大',steps:[],expect:[{selector:'#img',pan:true}]}])
 assert.deepEqual((await checkZoom(zoom)).issues,[])
 assert.ok((await checkZoom(zoom.replace('auto','hidden'))).issues.some(x=>x.code==='clipped'))
 for (const [bad,code] of [
  [content.replace('inline-block','inline-block;width:27px'),'split_label'],
  [content.replace('inline-block','inline-block;opacity:0'),'unreadable'],
  [content.replace('inline-block','inline-block;color:transparent'),'unreadable'],
  [content.replace('inline-block','inline-block;height:2px;overflow:hidden'),'clipped'],
  [content.replace('示数已改变','没有改变'),'wrong_text'],
  [content.replace('</details>','<div style="position:fixed;top:0;left:0;width:100%;height:100%;background:white;pointer-events:auto"></div></details>'),'obscured'],
  [content+'<img src="https://example.org/never-fetch.png">','external_resource']
 ]){
    const result=await check(bad,code==='wrong_text'?states:states.slice(0,1))
    assert.ok(result.issues.some(i=>i.code===code),code+' '+JSON.stringify(result.issues).slice(0,250))
 }
})

test('图形状态必须与解说同步，不能只更新文字',async()=>{
 const {interact}=require(path.resolve(path.dirname(script),'runtime.cjs'))
 const html='<svg width="100" height="70"><rect id="tank" width="80" height="60" fill="#2f6381"/></svg>'+
 '<p id="label">60</p><button>减半</button><script>document.querySelector("button").onclick=()=>{document.querySelector("#label").textContent="30";document.querySelector("#tank").setAttribute("height","30")}</script>'
 const states=[{name:'减半',steps:[{click:'button'}],expect:[{selector:'#label',changed:'text',contains:'30'},
   {selector:'#tank',attributes:{height:'30',fill:'#2f6381'}}]}]
 const testPage=(body,plan=states)=>interact(body,{states:plan},browser)
 assert.deepEqual((await testPage(html)).issues,[])
 const stale=await testPage(html.replace('"height","30"','"height","60"'))
 assert.ok(stale.issues.some(x=>x.code==='wrong_attribute'))
 const pinned=await testPage(html.replace('<rect id="tank"','<rect id="tank" style="height:60px"'))
 assert.deepEqual(pinned.issues.filter(x=>x.code==='wrong_geometry').map(x=>x.width),[320,390,768,1024,1440])
 for(const attributes of [[],{}, {height:30}, {'':'30'}]){
   await assert.rejects(testPage(html,[{...states[0],expect:[{selector:'#tank',attributes}]}]),/expectation/)
 }
})
