// Use a dot plot, not bars, so a local numeric range does not imply a zero baseline.
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const glyphs=(x,y,s,size=21,anchor='start',weight=400,ink='#29475a')=>
  '<text x="'+x+'" y="'+y+'" fill="'+ink+'" text-anchor="'+anchor+'" font-size="'+size+'" font-weight="'+weight+'">'+escape(s)+'</text>'
const position=(f)=>Number((187+374*f).toFixed(4))
export function chart(spec,states) {
  const s=states[0],h=162+54*s.points.length,ref=position(s.ref)
  const subject=s.points.concat({name:'平均值',fraction:s.fraction,value:s.mean})
  const area='<rect width="800" height="'+h+'" fill="#fcfcf8"/>'
  const edge=ref<260?'start':ref>425?'end':'middle'
  const label=glyphs(ref,34,'门槛 '+spec.threshold,21,edge,600,'#993913')
  const rows=subject.map(({name,fraction,value},i)=>{
    const y=78+54*i,x=position(fraction)
    const avg=i===subject.length-1, color=avg?'#00695d':'#29475a'
    const mark=avg?'<path fill="'+color+'" d="M'+x+' '+(y-13)+' l13 13 -13 13 -13 -13 Z"/>':
      '<circle cx="'+x+'" cy="'+y+'" r="8" fill="'+color+'"/>'
    const band=avg?'<rect x="14" y="'+(y-26)+'" width="772" height="52" fill="#e2f1e9" rx="4"/>':''
    return band+'<path stroke="#98aeb6" stroke-width="1.4" d="M187 '+y+' H561"/>'+
      glyphs(27,y+7,name,name.length>6?17:21,'start',avg?650:400,color)+
      glyphs(772,y+7,value,String(value).length>11?16:21,'end',avg?700:500,color)+
      '<g data-observation="'+i+'">'+mark+'</g>'
  }).join('')
  const line='<path d="M'+ref+' 48V'+(h-53)+'" stroke-width="2.6" stroke="#94380f" stroke-dasharray="5 6" fill="none"/>'
  const axis=glyphs(187,h-21,spec.min,20,'middle')+glyphs(561,h-21,spec.max,20,'middle')+glyphs(772,34,'单位 · '+spec.unit,19,'end')
  const height=h+46+(s.close?36:0)
  // Keep the comparison readable when only the first image is exported or printed.
  const summary='<rect width="800" y="'+h+'" height="'+(height-h)+'" fill="#edf4f2"/>'+
    states.map((state,i)=>glyphs(200+400*i,h+30,
       state.name+'　'+(state.accepted?'符合':'不符合'),17,'middle',620,
       state.accepted?'#006357':'#8d3716')).join('')+
    (s.close?glyphs(400,h+65,'差值很小，请看读数。相差 '+s.offset+' '+spec.unit,18,'middle',500):'')
  return {body:'<g font-family="Microsoft YaHei,PingFang SC,sans-serif">'+area+label+rows+line+axis+summary+'</g>',height,
    poses:states.map(({accepted})=>({accepted})),parts:null}
}
