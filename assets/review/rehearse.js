// Local, ungraded practice. All questions and answers are authored in the page.
// A practice session deliberately lives only as long as the page.
;(()=>{
'use strict'
function cycle(ids,random=Math.random){
 if(!Array.isArray(ids)||!ids.length||ids.some(k=>typeof k!=='string'||!k.trim())||new Set(ids).size!==ids.length)
   throw Error('需要互不相同的主题编号')
 const available=[...ids],lastVersion=new Map(),later=[]
 let regular=[],current=null,added=false,turn=0,streak=0
 function refill(){
   regular=available.slice()
   for(let i=regular.length-1;i>0;i--){
     const j=Math.floor(random()*(i+1))
     ;[regular[i],regular[j]]=[regular[j],regular[i]]
   }
 }
 function draw(first){
   if(first!==undefined&&(turn||!available.includes(first)))throw Error('仅首题能指定已有主题')
   if(!regular.length)refill()
   let id
   const free=k=>!later.some(t=>t.id===k)
   const idx=first===undefined?regular.findIndex(k=>free(k)&&k!==current):regular.indexOf(first)
   const due=later.length&&later[0].due<=turn
   // A backlog must not displace new topics permanently. Two retries earn one regular turn.
   if(due&&(streak<2||idx<0)){
     id=later.shift().id
     const at=regular.indexOf(id)
     if(at>=0)regular.splice(at,1)
     streak++
   }else{
     if(idx>=0)id=regular.splice(idx,1)[0]
     else id=available.find(k=>free(k)&&k!==current)||available.find(free)
     if(id===undefined)throw Error('无法选取下一题')
     streak=0
   }
   const variant=lastVersion.get(id)===false
   current=id
   lastVersion.set(id,variant)
   added=false
   turn++
   return {id,variant}
 }
 function queueAgain(){
   if(!current||added)return false
   later.push({id:current,due:turn+Math.min(2,available.length-1)})
   added=true
   return true
 }
 return {draw,queueAgain}
}
if(typeof module!=='undefined'&&module.exports)module.exports={cycle}
if(typeof document==='undefined')return
const panel=document.querySelector('dialog[data-practice-panel]')
if(!panel||typeof panel.showModal!=='function')return
const start=document.querySelector('[data-practice-start]')
const next=panel.querySelector('[data-next]')
const where=panel.querySelector('[data-deck]')
if(!start||!next||!where)return
// Preserve simple notation. Complex figures and equations need an authored equivalent.
function text(a,q){
 const fields=a?.querySelectorAll(q)
 if(fields?.length!==1)return ''
 const el=fields[0]
 if(el.hasAttribute('data-practice-text'))return el.getAttribute('data-practice-text').trim()
 if(el.matches('[hidden],[aria-hidden=true],[style]'))return ''
 let ok=true
 function copy(element){
   return Array.from(element.childNodes,n=>{
     if(n.nodeType===3)return n.data.replace(/[\t\r\n ]+/g,' ')
     if(n.nodeType===8)return ''
     if(n.nodeType!==1||n.matches('[hidden],[aria-hidden=true],[style],:not(sup,sub,br,strong,em,b,i,u,code,span,samp,kbd,small)')){
       ok=false
       return ''
     }
     if(n.localName==='br')return '\n'
     const v=copy(n)
     if(n.localName==='sup')return '^('+v+')'
     if(n.localName==='sub')return '_('+v+')'
     return v
   }).join('')
 }
 const line=copy(el)
 return ok?line.trim():''
}
const pairs=new Map()
for(const section of document.querySelectorAll('[data-study]')){
 const id=section.id
 const label=section.getAttribute('data-study')?.trim()
 if(!id||pairs.has(id)||!label)return
 const cases=['[data-recall]','[data-variant]'].map(key=>{
   const d=section.querySelector('details'+key)
   return ['summary','[data-answer]','[data-why]','[data-check]'].map(q=>text(d,q))
 })
 if(cases.flat().some(s=>!s)||cases[0][0]===cases[1][0])return
 pairs.set(id,{label,cases})
}
if(!pairs.size)return
const queue=cycle([...pairs.keys()])
const make=(tag,s,cls)=>{
 const node=document.createElement(tag)
 node.textContent=s
 if(cls)node.className=cls
 if(tag==='button')node.type='button'
 return node
}
function present(){
 const {id,variant}=queue.draw()
 const {label,cases}=pairs.get(id)
 const [prompt,result,reason,check]=cases[Number(variant)]
 const heading=make('h2',prompt,'rp-question')
 heading.tabIndex=-1
 const note=make('p','先说出你的判断，再说一条能验证它的现象。','rp-guide')
 const open=make('button','对照我的思路','rp-reveal')
 const detail=make('div','','rp-feedback')
 detail.hidden=true
 const answer=make('h3',result)
 answer.tabIndex=-1
 const again=make('button','还想练','rp-again')
 const feedback=make('p','','rp-status')
 feedback.setAttribute('role','status')
 const jump=make('a','回到'+label)
 jump.href='#'+encodeURIComponent(id)
 jump.addEventListener('click',()=>panel.close())
 detail.append(answer,make('p',reason),make('p',check,'rp-check'),again,jump,feedback)
 open.onclick=()=>{
    open.hidden=true
    note.hidden=true
    detail.hidden=false
    answer.focus({preventScroll:true})
    answer.scrollIntoView({block:'nearest'})
 }
 again.onclick=()=>{
    if(!queue.queueAgain())return
    again.setAttribute('aria-disabled','true')
    again.textContent='已加入再练'
    feedback.textContent=pairs.size>=3?'至少隔两题再练。连续加练时，会穿插其他课程。':pairs.size===2?'隔一题再练。':'下一题会切换条件。'
    feedback.scrollIntoView({block:'nearest'})
 }
 where.replaceChildren(make('p',label+(variant?'　·　换个条件':''),'rp-topic'),heading,note,open,detail)
 panel.scrollTop=0
 heading.focus({preventScroll:true})
}
start.onclick=()=>{
 panel.showModal()
 if(where.querySelector('.rp-feedback[hidden]')){
    panel.scrollTop=0
    where.querySelector('.rp-question').focus({preventScroll:true})
 }else present()
}
next.onclick=present
panel.addEventListener('close',()=>{
 if(!where.querySelector('.rp-feedback[hidden]'))where.replaceChildren()
})
start.hidden=false
})()
