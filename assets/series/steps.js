;(()=>{
 'use strict'
 const id=x=>document.getElementById(x)
 const all=(s,root=document)=>[...root.querySelectorAll(s)]
 const rows=all('[data-step]'), field=id('term'),local=id('scope'),hits=id('hits')
 const escText=(tag,value)=>{const el=document.createElement(tag);el.textContent=value;return el}
 const anchor=()=>id(location.hash.slice(1))
 const offset=()=>document.querySelector('.actions').getBoundingClientRect().bottom
 let active,selected,last,promptTimer
 function select(row){
   if(!row||row===active)return
   active?.classList.remove('here')
   active=row
   row.classList.add('here')
 }
 function current(){
   const article=id(document.querySelector('nav [aria-current]').hash.slice(1))
   // A keystroke can arrive before the scroll listener updates the chapter marker.
   if(active&&(article.contains(active)||active.contains(document.activeElement))){
     const r=active.getBoundingClientRect()
     if(r.top<innerHeight&&r.bottom>offset())return active
   }
   const own=all('[data-step]',article)
   return own.find(el=>el.getBoundingClientRect().bottom>offset())||own.at(-1)
 }
 function jump(row){
   if(!row)return
   cancel()
   select(row)
   if(location.hash!=='#'+row.id)location.hash=row.id
   row.scrollIntoView({block:'start',behavior:'instant'})
   const button=row.querySelector('[data-copy]'),rect=button?.getBoundingClientRect()
   const safe=rect&&rect.top>=offset()&&rect.bottom<=innerHeight&&rect.left>=0&&rect.right<=innerWidth
   ;(safe?button:row).focus({preventScroll:true})
 }
 function sync(){
   const el=anchor()
   select(el?.matches('[data-step]')?el:el?.querySelector('[data-step]'))
 }
 sync()
 addEventListener('hashchange',sync)
 document.addEventListener('focusin',ev=>select(ev.target.closest('[data-step]')))
 function notice(text){
   clearTimeout(promptTimer)
   id('notice').textContent=text
   promptTimer=setTimeout(()=>id('notice').textContent='',3200)
 }
 const catalog=rows.map(row=>{
   const unit=row.closest('article')
   const title=unit.querySelector('h2').textContent
   const action=row.querySelector('h3').textContent
   const line=row.querySelector('code')?.textContent
   const value=[row.dataset.at,title,action,line,...all('p',row).map(p=>p.textContent)].join(' ').toLowerCase()
   return {unit,row,title,action,line,value}
 })
 function find(){
   const q=field.value.toLowerCase().trim()
   const candidates=local.checked?catalog.filter(item=>item.unit===selected):catalog
   const exact=candidates.filter(item=>item.row.dataset.at.toLowerCase()===q)
   const words=q.split(/\s+/).filter(Boolean)
   const match=exact.length?exact:candidates.filter(item=>words.every(w=>{
     if(/^\d{1,3}(?:\.\d{1,3}){3}$/.test(w))return (item.value.match(/\b\d{1,3}(?:\.\d{1,3}){3}\b/g)||[]).includes(w)
     return item.value.includes(w)||item.row.dataset.at.toLowerCase().includes(w)
   }))
   hits.replaceChildren()
   id('count').textContent=match.length?'找到 '+match.length+' 步':'没有匹配步骤。试试去掉一个条件。'
   let pos=0
   function append(){
     const start=pos
     for(;pos<Math.min(start+30,match.length);pos++){
       const {row,title,action,line}=match[pos]
       const li=document.createElement('li'),link=document.createElement('a')
       link.href='#'+row.id
       link.append(escText('small',title+' · '+row.dataset.at),escText('b',action))
       if(line)link.append(escText('code',line))
       link.addEventListener('click',ev=>{ev.preventDefault();id('search').close();jump(row)})
       li.append(link);hits.append(li)
     }
     if(pos<match.length){
       const li=document.createElement('li'),btn=escText('button','再显示 '+Math.min(30,match.length-pos)+' 步')
       btn.onclick=()=>{li.remove();const prev=pos;append();hits.children[prev].firstChild.focus()}
       li.append(btn);hits.append(li)
     }
   }
   append()
 }
 function show(which){
   if(document.querySelector('dialog[open]'))return
   cancel()
   selected=current().closest('article')
   if(which==='context')id('context-body').replaceChildren(selected.querySelector('.map').cloneNode(true))
   if(which==='search')find()
   id(which).showModal()
   if(which==='search'){field.focus();field.select()}
 }
 function resume(){
   if(last)jump(last)
   else notice('这次阅读还没有成功复制过内容。')
 }
 all('[data-show]').forEach(b=>b.onclick=()=>show(b.dataset.show))
 all('[data-dismiss]').forEach(b=>b.onclick=()=>b.closest('dialog').close())
 id('resume').onclick=resume
 field.oninput=find;local.onchange=find

 // An older write must never overtake a newer one. The page does not execute the text.
 let queue=Promise.resolve(),ticket=0
 function copy(button){
   cancel()
   const row=button.closest('[data-step]'),value=row.querySelector('code').textContent,seq=++ticket
   select(row)
   queue=queue.then(async()=>{
     try{
       await navigator.clipboard.writeText(value)
       last=row
       if(seq===ticket)notice('已复制 · '+row.dataset.at+' · '+row.querySelector('.step-id a').textContent)
     }catch{
       if(seq===ticket)notice('未能写入剪贴板，请选中原文手动复制。')
     }
   })
 }
 all('[data-copy]').forEach(b=>b.onclick=()=>copy(b))
 let timer,held,prevX,prevY
 function cancel(){clearTimeout(timer);held=null}
 document.addEventListener('pointermove',e=>{
   if(e.pointerType!=='mouse'||e.buttons||!id('dwell').checked||(prevX===e.clientX&&prevY===e.clientY))return
   prevX=e.clientX;prevY=e.clientY
   const line=e.target.closest('.snippet')
   if(held===line)return
   cancel()
   const button=line?.querySelector('[data-copy=hover]')
   if(!button)return
   held=line
   timer=setTimeout(()=>{
     if(held===line&&document.hasFocus()&&!document.hidden&&id('dwell').checked&&
        !document.querySelector('dialog[open]')&&line.contains(document.elementFromPoint(prevX,prevY))){
       copy(button)
       held=line
     }
   },550)
 })
 document.addEventListener('pointerout',e=>{if(held&&!held.contains(e.relatedTarget))cancel()})
 for(const name of ['pointerdown','wheel','scroll','visibilitychange','pointercancel','touchstart','change'])
   document.addEventListener(name,cancel,{capture:true,passive:true})
 addEventListener('blur',cancel)
 addEventListener('resize',cancel)
 document.addEventListener('keydown',e=>{
   cancel()
   if(e.isComposing||e.metaKey||e.ctrlKey||e.altKey||document.querySelector('dialog[open],#rail.shown')||
      e.target.closest('input:not([type=checkbox]),textarea,select,[contenteditable]'))return
   const key=e.key.toLowerCase()
   if(!['f','g','r','?','j','k'].includes(key))return
   e.preventDefault()
   if(key==='r')return resume()
   if(key==='j'||key==='k'){
     const index=rows.indexOf(current())+(key==='j'?1:-1)
     return jump(rows[Math.max(0,Math.min(index,rows.length-1))])
   }
   show(key==='f'?'search':key==='g'?'context':'help')
 })
})()
