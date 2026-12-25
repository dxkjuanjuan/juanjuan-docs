// Check a real book, then introduce deliberate regressions.
'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const fs=require('node:fs')
const path=require('node:path')
const {execFileSync}=require('node:child_process')
const base=path.join(__dirname,fs.existsSync(path.join(__dirname,'../SKILL.md'))?'..':'../skills/juanjuan-docs')
const {inspect}=require(path.join(base,'scripts/series_check.cjs'))
test('批量对照每一册和剪贴板，错链、错抄和误复制各自定位',async t=>{
  const folder=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'series-check-'))
  t.after(()=>fs.rmSync(folder,{recursive:true,force:true}))
  const built=path.join(folder,'output'),job=path.join(folder,'sample.json')
  const spec=JSON.parse(fs.readFileSync(path.join(base,'assets/series.json'),'utf8'))
  spec.units[0].stages=[{"title":"同一站的两次记录","columns":["站点","时刻","雨量（mm）"],"records":[["甲","08","0"],["甲","09","3"]],"read":"两行都是甲，时刻不同。"},{"title":"合并成一行","columns":["站点","合计（mm）"],"records":[["甲","3"]],"read":"合计是 3 毫米，零也参加了相加。"}]
  fs.writeFileSync(job,JSON.stringify(spec))
  execFileSync(process.env.PYTHON||'python',['-B',path.join(base,'scripts/series.py'),'build',job,built])
  await assert.rejects(inspect(job,built),/trusted/)
  const good=await inspect(job,built,{trusted:true})
  assert.deepEqual(good.issues,[])
  assert.equal(good.status,'reader_required')
  for(const v of good.views){
    assert.deepEqual([v.steps,v.copies,v.articles,v.jumps],[6,3,6,22])
  }
  const file=path.join(built,'03-practice.html')
  const old=fs.readFileSync(file,'utf8')
  const changed=old.replaceAll('01-learn.html#unit-moment','01-learn.html#unit-arm')
    .replace('<code>=ABS(B1-A1)</code>','<code>=B1-A1</code>')
    .replace('navigator.clipboard.writeText(value)','navigator.clipboard.writeText(value+" ")')
  assert.notEqual(old,changed)
  const wrongCell=changed
    .replace('data-column="填什么">30<','data-column="含义">30<')
    .replace('先让 D3 算出 30','先让 D3 算出 40')
    .replace('01</a>　C1</div>','01</a>　B1</div>')
  fs.writeFileSync(file,wrongCell)
  const lesson=path.join(built,'01-learn.html')
  const swapped=fs.readFileSync(lesson,'utf8')
    .replace('03-practice.html#op-measure">去操作','02-recall.html#unit-arm">去操作')
    .replace('02-recall.html#unit-arm">去归纳','03-practice.html#op-measure">去归纳')
    .replace('雨量（mm）">3</td>','雨量（mm）">33</td>')
    .replace('合计是 3 毫米','合计是 30 毫米')
  fs.writeFileSync(lesson,swapped)
  const bad=await inspect(job,built,{trusted:true})
  assert.equal(bad.status,'revise')
  assert.ok(bad.issues.some(x=>x.issue==='column'&&x.width===390&&x.id==='arm'&&x.row===1&&x.column===3),
    JSON.stringify(bad.issues))
  for(const [id,kind] of [['arm/stage-1','record'],['arm/stage-2','stage'],['moment','links'],['measure','code'],['balance','copy'],['measure','assembly_link'],
       ['arm','recall_link'],['test','requires'],['measure','position']]){
    assert.deepEqual(bad.issues.filter(x=>x.id===id&&x.issue===kind).map(x=>x.width),[390,1440])
  }
})
