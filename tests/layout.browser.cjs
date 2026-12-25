'use strict'
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const root=path.join(__dirname,fs.existsSync(path.join(__dirname,'../SKILL.md'))?'..':'../skills/juanjuan-docs')
const {prove}=require(path.join(root,'scripts/layout.cjs'))
;(async()=>{
 const dir=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'layout-audit-'))
 try{
  const html=path.join(dir,'bad.html')
  fs.writeFileSync(html,'<!doctype html><meta charset="utf-8"><style>p{font:9px/1 sans-serif;color:#fafafa;background:white;width:1100px}h1{height:6px;overflow:hidden}</style><main><h1>题名</h1><p>这是一个需要修正的段落，字过小，版心过宽，白色的字几乎看不见。</p></main>')
  const report=await prove(html,path.join(dir,'result'),{trusted:false})
  const issues=new Set(report.issues.map(q=>q.issue))
  for(const key of ['contrast','width','small','clipped'])assert.ok(issues.has(key),key)
  assert.equal(report.status,'revise')
  await assert.rejects(prove(html,path.join(dir,'result'),{}))
  const nested='<main><p><span><strong>只有这句结论</strong></span></p><details><summary>看答案</summary><p><b>展开才有的字</b></p></details></main>'
  fs.writeFileSync(html,'<meta charset="utf-8"><style>body{background:white}strong,b{font-size:8px;color:white}</style>'+nested)
  const missed=await prove(html,path.join(dir,'nested'))
  for(const label of ['只有这句结论','展开才有的字'])for(const key of ['small','contrast']){
    const widths=new Set(missed.issues.filter(x=>x.label===label&&x.issue===key).map(x=>x.width))
    assert.deepEqual([...widths],[320,390,768,1024,1440],label+' '+key)
  }
  fs.writeFileSync(html,'<meta charset="utf-8">'+nested)
  assert.deepEqual((await prove(html,path.join(dir,'fixed'))).issues,[])
  fs.writeFileSync(html,'<meta charset="utf-8"><style>nav span{display:block;width:1ch;overflow-wrap:anywhere;font:15px monospace}</style><nav><a><span>03</span>标题</a></nav><span data-keep style="display:block;width:1ch">3 cm</span>')
  const split=await prove(html,path.join(dir,'number'))
  assert.deepEqual(split.issues.filter(i=>i.issue==='split_label'&&i.label==='03').map(i=>i.width),[320,390,768,1024,1440])
  assert.deepEqual(split.issues.filter(i=>i.issue==='split_label'&&i.label==='3 cm').map(i=>i.width),[320,390,768,1024,1440])
  console.log(JSON.stringify([...issues]))
 }finally{fs.rmSync(dir,{recursive:true,force:true})}
})().catch(e=>{console.error(e);process.exitCode=1})
