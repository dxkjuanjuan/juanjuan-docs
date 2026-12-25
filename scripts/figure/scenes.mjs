// Orthographic diagrams keep measurable distances and signal timing out of perspective.
const ink='#183846',teal='#006d62',fire='#a34016',rule='#acbfc2',paper='#fffef9'
const n=x=>Number(x.toFixed(4))
const path=(d,c=ink,w=3,dash='')=>'<path fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-linecap="round" d="'+d+'"'+(dash?' stroke-dasharray="'+dash+'"':'')+'/>'
const line=(x,y,u,v,c,w,d)=>path('M'+n(x)+' '+n(y)+'L'+n(u)+' '+n(v),c,w,d)
const rect=(x,y,w,h,c,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
const dot=(x,y,r,c)=>'<circle cx="'+n(x)+'" cy="'+n(y)+'" r="'+r+'" fill="'+c+'"/>'
const label=(x,y,t,c=ink,size=22,anchor='middle')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" fill="'+c+'" font-size="'+size+'" font-weight="600">'+t+'</text>'
const times=(k,f)=>Array.from({length:k},(_,i)=>f(i)).join('')
const down=(x,y,c)=>line(x,y,x,134,c,5)+path('M'+(x-8)+' 125l8 11 8-11',c,5)
function circuit(s,a) {
  const resistor=(x,y,v,c)=>rect(x-14,y,28,78,c,3)+rect(x-10,y+4,20,70,paper)+label(x+31,y+47,v+' Ω',c,21,'start')
  const branch=a.load===null?
    path('M532 154V190 M532 253V304',rule,3)+dot(532,190,6,rule)+dot(532,253,6,rule)+label(570,231,'开路',ink,22,'start'):
    path('M532 154V304',fire,4)+resistor(532,190,a.load,fire)
  return path('M220 32V304 M220 154H532 M220 304H532',ink,4)+
    dot(220,32,7,ink)+label(190,40,'+'+s.vin+' V',ink,24,'end')+
    resistor(220,53,s.top,ink)+resistor(220,190,s.lower,ink)+branch+
    path('M220 304V322 M197 322H243 M205 332H235 M213 342H227',ink,3)+
    label(185,310,'0 V',ink,21,'end')+dot(220,154,9,teal)+dot(220,304,6,ink)+
    path('M400 154V80H457',teal,3)+dot(400,154,5,teal)+label(478,88,a.readout,teal,24,'start')+
    label(532,337,a.load===null?'没有电流流过右支路':'右支路与下臂并联',fire,20)
}
function lever(s,a,all) {
  const full=Math.max(...all.map(r=>Math.max(r.leftCm,r.rightCm)))
  // Zoom both sides together when the two contact points would merge at full scale.
  const close=(a.leftCm+a.rightCm)*300/full<44
  const extreme=close?Math.max(5,a.leftCm,a.rightCm):full
  const step=300/extreme,x=n(400-a.leftCm*step),y=n(400+a.rightCm*step)
  const tick=extreme>40?5:1
  return label(400,43,(close?'局部 · ':'')+'每格 '+tick+' cm',ink,18)+
    label(182,43,a.leftN+' N  ×  '+a.leftCm+' cm',teal,24)+
    label(618,43,a.rightN+' N  ×  '+a.rightCm+' cm',fire,24)+
    path('M182 57V65H'+x+'V75',teal,1.8)+path('M618 57V65H'+y+'V75',fire,1.8)+
    down(x,76,teal)+down(y,76,fire)+
    rect(60,145,680,31,'#244650',6)+rect(60,143,680,22,'#c0d2d3',5)+
    times(2*Math.floor(extreme/tick)+1,i=>{
      const p=i-Math.floor(extreme/tick),u=400+p*tick*step
      return line(u,145,u,p%5===0?162:153,ink,1.4)
    })+dot(x,158,5,teal)+dot(y,158,5,fire)+
    '<path d="M400 176l-43 70h86Z" fill="'+ink+'"/>'+dot(400,212,9,paper)+
    rect(338,244,124,9,'#536d78',3)+label(180,223,'左  '+a.leftN*a.leftCm+' N·cm',teal)+
    label(620,223,'右  '+a.rightN*a.rightCm+' N·cm',fire)+
    rect(102,279,596,56,'#edf3ee',6)+label(400,316,a.readout,ink,24)
}
function waves(s,a){
  function plot(mid,hz,c,which) {
    const x=t=>112+t*54
    const curve=times(481,i=>(i?'L':'M')+n(x(i/40))+' '+n(mid-49*Math.cos(2*Math.PI*hz*i/(s.rate*40))))
    return label(110,mid-69,which+'  '+hz+' Hz',c,23,'start')+
      times(13,i=>line(x(i),mid-52,x(i),mid+52,rule,1))+
      line(112,mid,760,mid,ink,1)+label(91,mid+7,'0',ink,18,'end')+
      label(91,mid-42,'+1',ink,18,'end')+label(91,mid+56,'−1',ink,18,'end')+
      path(curve,c,3)+a.samples.map((v,i)=>dot(x(i),mid-49*v,7,paper)+dot(x(i),mid-49*v,5,ink)).join('')
  }
  return plot(100,a.hz,teal,'输入')+plot(273,a.folded,fire,'等效')+
    times(7,i=>label(112+i*108,354,i*2,ink,18))+label(87,354,'采样序号',ink,18,'end')
}
function slope(s,a){
  const span=Math.max(1,Math.abs(a.dy),Math.abs(a.dx))
  const g=204/span,dx=a.dx*g,dy=-a.dy*g
  const u=400-dx/2,v=177-dy/2,x=u+dx,y=v+dy
  const mesh=times(7,i=>line(247+i*51,24,247+i*51,330,rule,1)+line(247,24+i*51,553,24+i*51,rule,1))
  const segment=a.dx||a.dy?line(u-.17*dx,v-.17*dy,x+.17*dx,y+.17*dy,ink,4):''
  const bridge=a.dx&&a.dy?line(u,v,x,v,fire,3,'7 6')+line(x,v,x,y,teal,3,'7 6'):''
  return mesh+segment+bridge+dot(u,v,11,ink)+dot(x,y,7,teal)+
    label(120,110,'A ('+s.x0+', '+s.y0+')',ink)+label(120,154,'B ('+a.x+', '+a.y+')',teal)+
    label(677,110,'Δx = '+a.dx,fire)+label(677,154,'Δy = '+a.dy,teal)+
    label(120,252,'每格 '+span/4,ink,20)+label(400,354,a.readout,ink,21)
}
const views={divider:circuit,lever,sampling:waves,slope}
export function scenes(spec,states) {
  const body=states.map((s,i)=>'<g data-scene="'+i+'" display="'+(i?'none':'inline')+'">'+views[spec.kind](spec,s,states)+'</g>').join('')
  return {body:'<g font-family="Microsoft YaHei,PingFang SC,sans-serif">'+rect(0,0,800,362,paper)+body+'</g>',parts:null,poses:states.map((_,scene)=>({scene}))}
}
