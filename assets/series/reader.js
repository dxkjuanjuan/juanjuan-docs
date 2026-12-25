// Keep real file links and a complete static document when scripting is disabled.
;(()=>{
 const $=s=>document.querySelector(s)
 const docs=[...document.querySelectorAll('article')]
 const nav=[...document.querySelectorAll('#rail nav a')]
 const tabs=[...document.querySelectorAll('a[data-page]')]
 const rail=$('#rail'),menu=$('#menu'),narrow=matchMedia('(max-width:870px)')
 const close=()=>{
   if(rail.contains(document.activeElement)&&narrow.matches)menu.focus({preventScroll:true})
   rail.classList.remove('shown')
   menu.setAttribute('aria-expanded','false')
 }
 menu.addEventListener('click',()=>{
   if(rail.classList.contains('shown'))return close()
   rail.classList.add('shown')
   menu.setAttribute('aria-expanded','true')
   ;(rail.querySelector('[aria-current]')||nav[0]).focus()
 })
 narrow.addEventListener('change',close)
 document.addEventListener('keydown',ev=>{
   if(!rail.classList.contains('shown'))return
   if(ev.key==='Escape'){close();menu.focus();ev.preventDefault()}
   if(ev.key==='Tab'&&((ev.shiftKey&&document.activeElement===nav[0])||
     (!ev.shiftKey&&document.activeElement===nav.at(-1)))){
     ev.preventDefault()
     ;(ev.shiftKey?nav.at(-1):nav[0]).focus()
   }
 })
 rail.addEventListener('click',ev=>{if(ev.target.closest('a'))close()})
 const offset=()=>$('.bar').getBoundingClientRect().bottom+($('.actions')?.offsetHeight||0)
 let selected,pin
 function show(article){
   if(selected===article||!article)return
   selected=article
   const idx=docs.indexOf(article)
   for(const [i,a] of nav.entries()){
     if(i===idx)a.setAttribute('aria-current','location')
     else a.removeAttribute('aria-current')
   }
   for(const tab of tabs) {
     const file=tab.getAttribute('href').split('#')[0]
     const corresponding=[...article.querySelectorAll('.across a')].find(a=>a.getAttribute('href').startsWith(file+'#'))
     if(corresponding)tab.setAttribute('href',corresponding.getAttribute('href'))
   }
   const box=nav[idx].getBoundingClientRect(),frame=rail.getBoundingClientRect()
   if(!narrow.matches&&(box.bottom>frame.bottom||box.top<frame.top))rail.scrollTop+=box.top-frame.top-20
 }
 function sync(){
   const end=scrollY>0&&document.documentElement.scrollHeight-innerHeight-scrollY<3
   const focus=offset()+Math.min(innerHeight*.18,140)
   if(pin){
     const r=pin.getBoundingClientRect()
     if(r.bottom>offset()&&r.top<(end?innerHeight:focus))return
     pin=null
   }
   show(end?docs.at(-1):docs.findLast(x=>x.getBoundingClientRect().top<=focus)||docs[0])
 }
 function target(){
   const el=document.getElementById(location.hash.slice(1))
   pin=el?.closest('article')?el:null
   if(pin)show(pin.closest('article'))
   else sync()
 }
 addEventListener('hashchange',target)
 addEventListener('resize',sync)
 addEventListener('scroll',sync,{passive:true})
 addEventListener('beforeprint',()=>{
   document.querySelectorAll('details[data-recall]:not([open])').forEach(el=>{el.open=true;el.dataset.printOpened=''})
 })
 addEventListener('afterprint',()=>{
   document.querySelectorAll('[data-print-opened]').forEach(el=>{el.open=false;delete el.dataset.printOpened})
 })
 document.body.classList.add('ready')
 target()
})()
