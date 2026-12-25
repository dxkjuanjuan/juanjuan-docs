// Exercise trusted offline books against their input, without touching the system clipboard.
'use strict'
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const digest=b=>createHash('sha256').update(b).digest('hex')
const files=['01-learn.html','02-recall.html','03-practice.html']

async function readVolume({spec,files,page}){
  const issues=[]
  const all=(el,s)=>Array.from(el.querySelectorAll(s))
  const content=el=>el?.textContent.trim()
  const visible=el=>el&&el.checkVisibility({visibilityProperty:true,opacityProperty:true})&&el.getClientRects().length>0
  const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y)
  const bad=(id,issue,where={})=>issues.push({issue,id,file:files[page],width:innerWidth,...where})
  const definitions=new Map(),preparations=new Map()
  const pad=i=>String(i+1).padStart(2,'0')
  function table(unit,root,columns,records){
    if(!root||!same(all(root,'thead th').map(content),columns)){
      bad(unit,'headers')
      return
    }
    const rows=all(root,'tbody tr')
    if(rows.length!==records.length)bad(unit,'rows')
    const mobile=getComputedStyle(root.querySelector('thead')).clipPath!=='none'
    for(const [n,r] of rows.entries()){
      const cells=all(r,'th,td')
      if(!same(cells.map(content),records[n])||!cells.every(visible))bad(unit,'record',{row:n+1})
      for(const [k,cell] of cells.entries()){
        const label=getComputedStyle(cell,'::before')
        if(cell.dataset.column!==columns[k]||(mobile&&(label.display==='none'||label.visibility==='hidden'||
           label.content!==JSON.stringify(columns[k]))))bad(unit,'column',{row:n+1,column:k+1})
      }
    }
  }
  const link=(u,n)=>files[n]+(n===2?'#op-'+u.jump:'#unit-'+u.id)
  const routes=u=>files.flatMap((_,n)=>n===page?[]:[link(u,n)])
  const paths=el=>all(el,'a[href]').map(a=>a.getAttribute('href')).filter(x=>!x.startsWith('#')&&!/^https?:/i.test(x))
  const different=(el,want)=>!visible(el)||content(el)!==want
  let jumps=0,steps=0,copies=0
  const books=all(document,'main article')
  if(books.length!==spec.units.length||document.body.dataset.volume!==String(page+1)||
      different(document.querySelector('h1'),spec.title))bad('book','structure')
  const bar=document.querySelector('header.bar')
  if(!bar||!same(paths(bar),routes(spec.units[0])))bad('book','tabs')
  else jumps+=2
  for(const [idx,u] of spec.units.entries()){
    const article=books[idx]
    if(!article||article.id!=='unit-'+u.id||different(article.querySelector('h2'),u.title)){
      bad(u.id,'chapter')
      continue
    }
    const expected=routes(u)
    if(page===0){
      const stages=all(article,'[data-stage]')
      if(stages.length!==(u.stages||[]).length)bad(u.id,'stage_count')
      for(const [n,s] of (u.stages||[]).entries()){
        const id=u.id+'/stage-'+(n+1),root=stages[n]
        if(root?.dataset.stage!==String(n+1)||different(root.querySelector('caption'),s.title)||
           different(root.querySelector('p'),s.read))bad(id,'stage')
        table(id,root?.querySelector('table.data'),s.columns,s.records)
      }
      expected.push(link(u,1))
      const jobs=[u.assembly,...(u.variants||[])].filter(Boolean)
      const derivations=all(article,'[data-assembly]')
      if(derivations.length!==jobs.length)bad(u.id,'assembly_count')
      for(const [n,job] of jobs.entries()){
        const to=files[2]+'#op-'+job.step
        expected.push(to)
        const section=derivations[n],a=section?.querySelector('a')
        if(section?.dataset.assembly!==job.step||!visible(a)||a.getAttribute('href')!==to)bad(job.step,'assembly_link')
      }
      const answer=article.querySelector('.ponder + a')
      if(!visible(answer)||answer.getAttribute('href')!==link(u,1))bad(u.id,'recall_link')
    }
    const found=paths(article)
    jumps+=found.length
    if(!same(found.sort(),expected.sort())||
       !same(paths(article.querySelector('.across')||article),routes(u)))bad(u.id,'links')
    if(page!==2){
      const cores=all(article,'[data-core]')
      const reused=all(article,'[data-applies] a')
      if(!same(reused.map(a=>a.hash),(u.applies||[]).map(term=>'#'+definitions.get(term)?.id))||
         reused.some((a,n)=>!visible(a)||!content(a).startsWith(u.applies[n])))bad(u.id,'applies')
      const concepts=u.concepts||[]
      if(cores.length!==concepts.length)bad(u.id,'terms')
      for(const [i,c] of concepts.entries()){
        const el=cores[i]
        definitions.set(c.term,el)
        const source=el?.querySelector('[data-part=source]')
        const terms=page===1?['definition']:['definition','plain','event']
        if(!el||el.dataset.core!==c.term||terms.some(k=>different(el.querySelector('[data-part='+k+']'),c[k]))||
           !visible(source)||![c.form,c.authority,c.locator].every(s=>content(source).includes(s))||
           source.querySelector('a')?.getAttribute('href')!==c.url)bad(u.id,'definition')
      }
      const question=article.querySelector('.ponder')
      if(!visible(question)||!content(question).endsWith(u.question))bad(u.id,'question')
      if(page===1){
        table(u.id,article.querySelector('table.data'),['容易混淆','判断依据','例子或边界'],u.contrast)
        const fold=article.querySelector('details[data-recall]')
        if(!fold||fold.open)bad(u.id,'recall')
        else {
          fold.querySelector('summary').click()
          const answers=all(fold,'[data-answer] p')
          if(!answers.every(visible)||!same(answers.map(content),[u.answer,u.why,u.verify]))bad(u.id,'solution')
          fold.querySelector('summary').click()
        }
      }
      continue
    }
    const map=article.querySelector('.map')
    if(!map||different(map.querySelector('p'),u.work.setting))bad(u.id,'setting')
    table(u.id,map?.querySelector('table.data'),u.work.columns,u.work.records)
    const ops=all(article,'[data-step]')
    if(ops.length!==u.work.steps.length)bad(u.id,'count')
    for(const [i,s] of u.work.steps.entries()){
      steps++
      const row=ops[i]
      if(!row||row.id!=='op-'+s.id||row.dataset.at!==s.at||different(row.querySelector('h3'),s.action)){
        bad(s.id,'step')
        continue
      }
      if(different(row.querySelector('.step-id'),pad(i)+'　'+s.at))bad(s.id,'position')
      const pre=row.querySelector('[data-required]'),links=all(row,'[data-required] a')
      const needs=s.requires||[]
      const expectedPrep=needs.map(k=>preparations.get(k))
      if(!same(links.map(a=>a.hash),needs.map(k=>'#op-'+k))||!same(links.map(content),expectedPrep)||
         (needs.length?different(pre,s.whyFirst+'　先看　'+expectedPrep.join('、')):pre!==null))bad(s.id,'requires')
      preparations.set(s.id,pad(idx)+' 节 · '+pad(i)+' 步 · '+s.at+' · '+s.action)
      if(different(row.querySelector(':scope>p:not([data-required])'),s.note)||
         different(row.querySelector('.check'),'核对'+s.expect)||different(row.querySelector('.fix'),'若不符'+s.ifWrong))bad(s.id,'instruction')
      const code=row.querySelector('code'),button=row.querySelector('[data-copy]')
      if(code?.textContent!==s.code||(code&&!visible(code)))bad(s.id,'code')
      if(s.copy==='off'){
        if(button)bad(s.id,'unexpected_button')
        continue
      }
      if(!visible(button)||button.dataset.copy!==s.copy){
        bad(s.id,'button')
        continue
      }
      window.seriesWrites.length=0
      button.click()
      await new Promise(resolve=>setTimeout(resolve,0))
      if(!same(window.seriesWrites,[s.code]))bad(s.id,'copy')
      else copies++
    }
  }
  return {issues,jumps,steps,copies,articles:books.length}
}

async function inspect(job,folder,{trusted=false}={}){
  if(!trusted)throw Error('仅在复核过的本地成品上指定 --trusted')
  const input=fs.readFileSync(job)
  const spec=JSON.parse(input.toString('utf8').replace(/^\uFEFF/,''))
  if(!Array.isArray(spec.units)||!spec.units.length)throw Error('需要生成时的完整底稿')
  const pages=files.map(f=>fs.readFileSync(path.join(folder,f)))
  const {chromium}=require('playwright')
  const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.TEACHING_BROWSER||undefined})
  const views=[],issues=[]
  try{
    const context=await browser.newContext({offline:true,serviceWorkers:'block',acceptDownloads:false,reducedMotion:'reduce'})
    await context.route('**/*',route=>route.abort())
    for(const width of [390,1440]){
      const view={width,articles:0,steps:0,copies:0,jumps:0}
      for(const [page,bytes] of pages.entries()){
        const tab=await context.newPage()
        tab.on('pageerror',()=>issues.push({issue:'script',file:files[page],width}))
        await tab.setViewportSize({width,height:820})
        await tab.evaluate(()=>{
          window.seriesWrites=[]
          Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{window.seriesWrites.push(s)}}})
        })
        await tab.setContent(bytes.toString('utf8'),{waitUntil:'load',timeout:30000})
        const check=await tab.evaluate(readVolume,{spec,files,page})
        for(const key of ['articles','steps','copies','jumps'])view[key]+=check[key]
        issues.push(...check.issues)
        await tab.close()
      }
      views.push(view)
    }
    if(digest(input)!==digest(fs.readFileSync(job))||pages.some((b,i)=>digest(b)!==digest(fs.readFileSync(path.join(folder,files[i])))))
      throw Error('检查期间底稿或成品已变更')
    return {status:issues.length?'revise':'reader_required',plan:digest(input),books:pages.map(digest),views,issues,
      clipboard:'simulated',pending:['real_reader','link_navigation','real_clipboard','execution','print']}
  }finally{await browser.close()}
}

module.exports={inspect}
if(require.main===module){
  const [job,folder,flag,...rest]=process.argv.slice(2)
  if(!job||!folder||flag!=='--trusted'||rest.length)throw Error('node scripts/series_check.cjs plan.json folder --trusted')
  inspect(job,folder,{trusted:true}).then(report=>{
    console.log(JSON.stringify(report))
    if(report.issues.length)process.exitCode=2
  }).catch(err=>{console.error(err.message);process.exitCode=2})
}
