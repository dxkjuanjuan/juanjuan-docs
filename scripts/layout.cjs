'use strict'
// Capture rendered evidence. Static by default; live mode is only for reviewed local scripts.
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const sum=x=>createHash('sha256').update(x).digest('hex')

function measure(){
 const issues=[],warnings=[],seen=new Set()
 const note=(el,issue,box,warning=false)=>{
   const label=(el.innerText||el.getAttribute('alt')||el.tagName).trim().replace(/\s+/g,' ').slice(0,56)
   const signature=issue+' '+label
   if(seen.has(signature))return
   seen.add(signature)
   ;(warning?warnings:issues).push({issue,label,y:Math.round(box.top+scrollY),width:innerWidth})
 }
 const channels=s=>{
   if(!s.startsWith('rgb'))return null
   const a=s.match(/[\d.]+/g).map(Number)
   return a.length===3||a[3]===1?a.slice(0,3):null
 }
 function background(el){
   for(let p=el;p;p=p.parentElement){
     const c=getComputedStyle(p)
     if(c.opacity!=='1'||c.backgroundImage!=='none')return null
     const paint=channels(c.backgroundColor)
     if(paint)return paint
     if(!c.backgroundColor.endsWith(', 0)'))return null
   }
   return [255,255,255]
 }
 function luminance(rgb){
   const [r,g,b]=rgb.map(n=>n/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
   return .2126*r+.7152*g+.0722*b
 }
 const page=document.documentElement
 if(page.scrollWidth>innerWidth+1)note(page,'width',page.getBoundingClientRect())
 const select='h1,h2,h3,h4,p,blockquote,figcaption,li,th,td,code,button,a,summary,caption,label,small,main img,[data-keep]'
 const elements=new Set(document.querySelectorAll(select))
 const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT)
 while(walker.nextNode()){
   const node=walker.currentNode,host=node.parentElement
   if(!node.data.trim()||!host||host.closest('style,script,template,svg,noscript,dialog:not([open]),.skip'))continue
   if(host.checkVisibility({visibilityProperty:true}))elements.add(host)
 }
 for(const el of elements){
   const rect=el.getBoundingClientRect(),c=getComputedStyle(el)
   if(!rect.width||!rect.height||c.visibility==='hidden'||el.matches('.skip')||el.closest('dialog:not([open])'))continue
   const head=el.closest('thead')
   if(head&&getComputedStyle(head).clipPath!=='none'&&el.closest('.data'))continue
   const region=el.closest('[role=region],.jj-window')
   if(!region&&(rect.x< -1||rect.right>innerWidth+1))note(el,'width',rect)
   if(el instanceof HTMLImageElement){
     if(!el.complete||!el.naturalWidth)note(el,'decode',rect)
     continue
   }
   if((el.scrollHeight>el.clientHeight+2&&el.clientHeight&&['hidden','clip'].includes(c.overflowY))||
      (el.scrollWidth>el.clientWidth+2&&el.clientWidth&&['hidden','clip'].includes(c.overflowX)))note(el,'clipped',rect)
   if(el.matches('[data-keep]')||(el.matches('nav a>span:first-child')&&/^\d{1,4}$/.test(el.textContent.trim()))){
     const range=document.createRange()
     range.selectNodeContents(el)
     const boxes=[...range.getClientRects()].filter(b=>b.width&&b.height)
     const top=boxes[0]?.top
     if(boxes.some(b=>Math.abs(b.top-top)>.75*parseFloat(c.fontSize)))note(el,'split_label',rect)
   }
   if(![...el.childNodes].some(n=>n.nodeType===Node.TEXT_NODE&&n.textContent.trim()))continue
   const pt=parseFloat(c.fontSize),large=pt>=24||pt>=18.7&&Number(c.fontWeight)>=700
   if(pt<12.9)note(el,'small',rect)
   if(el.matches('p,blockquote')&&parseFloat(c.lineHeight)/pt<1.4)note(el,'leading',rect,true)
   if(el.matches('p,blockquote')&&rect.width/pt>48)note(el,'line_length',rect,true)
   const rgb=channels(c.color),bg=background(el)
   if(!rgb||!bg){note(el,'manual_color',rect,true);continue}
   const x=luminance(rgb),y=luminance(bg)
   if((Math.max(x,y)+.05)/(Math.min(x,y)+.05)<(large?3:4.5))note(el,'contrast',rect)
 }
 return {issues,warnings,height:page.scrollHeight}
}

async function prove(input,output,{trusted=false,executablePath=process.env.TEACHING_BROWSER}={}){
 if(fs.existsSync(output))throw new Error('请使用新的输出目录')
 if(!/\.html?$/i.test(input))throw Error('需要单文件 HTML')
 const {chromium}=require('playwright')
 const source=fs.readFileSync(input)
 const issues=[],warnings=[],views=[],screens=[]
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:executablePath||undefined})
 const dir=path.dirname(output)
 fs.mkdirSync(dir,{recursive:true})
 const stage=fs.mkdtempSync(path.join(dir,'.layout-'))
 function put(name,bytes){
   fs.writeFileSync(path.join(stage,name),bytes,{flag:'wx'})
   return {file:name,sha256:sum(bytes)}
 }
 try{
   const context=await browser.newContext({offline:true,javaScriptEnabled:trusted,reducedMotion:'reduce',
     serviceWorkers:'block',acceptDownloads:false})
   await context.route('**/*',r=>r.abort())
   const page=await context.newPage()
   page.setDefaultTimeout(18000)
   page.on('pageerror',e=>issues.push({issue:'script',label:e.message.slice(0,120)}))
   const policy='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\';'+
     (trusted?' script-src \'unsafe-inline\';':'')+'">'
   await page.setContent('<!doctype html>'+policy+source.toString('utf8'),{waitUntil:'load'})
   await page.evaluate(async()=>{
     for(const im of document.images)im.loading='eager'
     await Promise.allSettled(Array.from(document.images,im=>im.decode()))
     await document.fonts.ready
   })
   for(const width of [320,390,768,1024,1440]){
     await page.setViewportSize({width,height:860})
     await page.evaluate(()=>window.scrollTo(0,0))
     const check=await page.evaluate(measure)
     issues.push(...check.issues);warnings.push(...check.warnings)
     if(await page.locator('details:not([open])').count()){
       const expanded=await page.evaluate(()=>{
         const closed=[...document.querySelectorAll('details:not([open])')]
         closed.forEach(el=>el.open=true)
         return closed.map(el=>[...document.querySelectorAll('details')].indexOf(el))
       })
       const open=await page.evaluate(measure)
       for(const key of ['issues','warnings']){
         const known=new Set(check[key].map(x=>x.issue+' '+x.label))
         for(const item of open[key])if(!known.has(item.issue+' '+item.label)){
           ;(key==='issues'?issues:warnings).push({...item,state:'expanded'})
         }
       }
       await page.evaluate(indexes=>{
         const all=document.querySelectorAll('details')
         for(const i of indexes)all[i].open=false
       },expanded)
     }
     views.push({width,height:check.height})
     screens.push(put('start-'+width+'.png',await page.screenshot({animations:'disabled'})))
     if([390,1440].includes(width)){
       const targets=page.locator('main article h2, main figure, main table.data, main [data-assembly], main [data-step]:first-of-type')
       const n=await targets.count()
       if(n>60)warnings.push({issue:'sampled',width,total:n,kept:60})
       const positions=new Set(Array.from({length:Math.min(60,n)},(_,i)=>n>60?Math.round(i*(n-1)/59):i))
       for(const i of positions){
         const loc=targets.nth(i)
         if(!(await loc.isVisible()))continue
         const top=await loc.evaluate(el=>{
           const y=el.getBoundingClientRect().top+scrollY
           window.scrollTo({top:Math.max(0,y-145),behavior:'instant'})
           return Math.round(window.scrollY)
         })
         screens.push({...put('detail-'+width+'-'+(i+1)+'.png',await page.screenshot({animations:'disabled'})),width,top})
       }
     }
   }
   await page.evaluate(()=>{window.scrollTo(0,0);document.querySelectorAll('main details').forEach(d=>d.open=true)})
   const print=put('print.pdf',await page.pdf({format:'A4',preferCSSPageSize:true,printBackground:true}))
   if(sum(fs.readFileSync(input))!==sum(source))throw Error('渲染期间源文件已改变')
   const result={status:issues.length?'revise':'read_screens',html:sum(source),trusted,issues,warnings,views,screens,print,
     pending:['human_readback','unmarked_overlaps','complex_backgrounds','cross_links','print_pages']}
   put('layout.json',Buffer.from(JSON.stringify(result,null,2)))
   if(fs.existsSync(output))throw new Error('目标已有文件')
   fs.renameSync(stage,output)
   return result
 }finally{
   await browser.close()
   if(fs.existsSync(stage))fs.rmSync(stage,{recursive:true,force:true})
 }
}
module.exports={prove}
if(require.main===module){
 const [file,folder,flag,...rest]=process.argv.slice(2)
 if(!file||!folder||flag&&flag!=='--trusted'||rest.length)throw Error('node layout.cjs file.html new-directory [--trusted]')
 prove(file,folder,{trusted:flag==='--trusted'}).then(({status,issues,warnings,screens})=>{
   console.log(JSON.stringify({status,issues:issues.slice(0,5),warnings:warnings.length,screens:screens.length}))
   if(issues.length)process.exitCode=2
 }).catch(e=>{console.error(e.message);process.exitCode=2})
}
