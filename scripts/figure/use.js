// Progressive enhancement. Multiple figures on one page need only one copy.
;(()=>{
 for (const figure of document.querySelectorAll('[data-jj-figure]:not([data-live])')) {
   const controls=[...figure.querySelectorAll('[data-pose]')]
   if (!controls.length) continue
   const zoom=figure.querySelector('.jf-zoom')
   const area=figure.querySelector('.jf-window')
   const art=area.querySelector('svg')
   const table=figure.querySelector('.jf-more')
   const slider=art.querySelector('[data-slide]')
   const scenes=[...art.querySelectorAll('[data-scene]')]
   const lamps=[...art.querySelectorAll('[data-bulb]')]
   const states=controls.map(button=>JSON.parse(button.dataset.pose))
   const rows=[...figure.querySelectorAll('.jf-rows tbody tr')]
   function go(index) {
     const pose=states[index]
     const [step,readout,explanation]=[...rows[index].cells].map(c=>c.textContent)
     for(const g of scenes)g.setAttribute('display',Number(g.dataset.scene)===pose.scene?'inline':'none')
     if(slider)slider.setAttribute('transform',pose.move)
     for(const g of lamps)g.dataset.on=String(Number(pose.lit.includes(g.dataset.bulb)))
     controls.forEach((b,i)=>b.setAttribute('aria-pressed',String(index===i)))
     const line=step+'　'+readout
     const [caption,value]=figure.querySelectorAll('.jf-value span')
     caption.textContent=step
     value.textContent=readout
     figure.querySelector('.jf-explain').textContent=explanation
     art.setAttribute('aria-label',line+'。'+explanation+' '+figure.querySelector('.jf-legend').textContent)
     if('accepted' in pose)figure.dataset.accepted=String(pose.accepted)
     figure.dataset.position=String(index)
   }
   controls.forEach((button,i)=>{
     button.addEventListener('click',()=>go(i))
     button.addEventListener('keydown',e=>{
       const n=controls.length
       const j={ArrowLeft:(i+n-1)%n,ArrowRight:(i+1)%n,Home:0,End:n-1}[e.key]
       if(Number.isInteger(j)){
         e.preventDefault(); e.stopPropagation()
         controls[j].focus({preventScroll:true})
         go(j)
         controls[j].scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'})
       }
     })
   })
   zoom.addEventListener('click',()=>{
     const large=area.toggleAttribute('data-large')
     zoom.textContent=large?'还原图幅':'放大细看'
     zoom.setAttribute('aria-pressed',String(large))
     area.tabIndex=large?0:-1
     if(large){
       area.focus({preventScroll:true})
       area.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'})
     }
   })
   let wasOpen
   window.addEventListener('beforeprint',()=>{wasOpen=table.open;table.open=true})
   window.addEventListener('afterprint',()=>{table.open=wasOpen})
   table.open=false
   figure.dataset.live=''
 }
})()
