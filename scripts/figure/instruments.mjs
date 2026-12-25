import {ticks as labelTicks} from './model.mjs'
import * as k from './vendor/anatomy.mjs'
import {audit,bench,draw} from './bench.mjs'

export function switchboard(spec,states) {
  const n=spec.ports.length, step=48
  const W=step*n+64,D=120
  const {block,base,P,outline,parts,rivets}=bench(W,D+6,36,31,68)
  const labelEdge=base(spec.kind==='router'?'IP    /    PREFIX':spec.kind==='switch'?'MAC    /    RX + TX':'LAG    /    SELECT',W,D)
  const face={x:16,y:38,w:W-32,d:67,r:4}
  block('灯板',[16,38,26,W-32,67,2],'shadow',4,outline(k.insetPlan(face,2),28)+rivets(k.corners(face,6),28))
  for(let x=labelEdge+14;x<W-19;x+=7) block('散热槽'+x,[x,9,26,3,17,.55],'graphite',1.4)
  const refs=[]
  for(let i=0;i<n;i++){
    const x=32+(i+.5)*step,j=i+1
    const number=k.faceTextSvg(k.topMatrix([x,61],28.8,P),String(j).padStart(2,'0'),{size:12,anchor:'middle'})
    block('背板'+j,[x-17,44,28,34,56,.8],'ivory',2,number+outline({x:x-15,y:46,w:30,d:52,r:1.5},28.8))
    for(const [y,w,row] of [[68,12,1],[83,24,2]]){
      block('灯槽'+j+'-'+row,[x-w/2-2,y,28.8,w+4,11,1.2],'graphite',1.8)
      block('发光面'+j+'-'+row,[x-w/2,y+1.5,30,w,8,1.8],'lamp',1)
      const key=row+'-'+j
      const hardware=parts.at(-1)
      refs.push({key,hardware})
    }
    block('屏蔽罩'+j,[x-16,D,7,32,3,18],'metal',.6)
    block('内壁'+j,[x-14,D+3,9,28,.75,14],'graphite',0)
    block('卡舌'+j,[x-5,D+3,7,10,.75,2],'graphite',0)
    for(let t=0;t<8;t++) block('触片'+j+'-'+t,[x-11.25+3*t,D+3.75,18,1.4,.5,4],'gold',0)
    block('口沿'+j,[x-13,D+3.75,9.5,26,.7,1.2],'shadow',0)
    block('压条'+j,[x-15,110,26,30,3,1],'metal',1,rivets([[x-11,111.5],[x+11,111.5]],27))
  }
  const poses=states.map(s=>{
    const top=s.up||[s.input],bottom=s.active||s.outputs
    return {lit:[...top.map(x=>'1-'+x),...bottom.map(x=>'2-'+x)]}
  })
  for(const {key,hardware} of refs) {
    hardware.svg='<g data-bulb="'+key+'" data-on="'+Number(poses[0].lit.includes(key))+'">'+hardware.svg+'</g>'
  }
  return {body:draw(parts,P),parts:parts.length,poses}
}

export function indicator(spec,states) {
  const W=420,D=120,L=60,span=300
  const {block,base,P,parts,rivets,outline}=bench(W,D,55,34,71)
  base('L  /  50     DIV',W,D)
  for(let i=0;i<10;i++)block('槽'+i,[W-85+6*i,9,26,2.3,12,.6],'shadow')
  block('观察窗',[129,8,26,186,12,.8],'metal',2,
    outline({x:131,y:10,w:182,d:8,r:1},26.8)+rivets([[135,14],[309,14]],26.8))
  for(const x of [25,383]){
    block('限位座'+x,[x,27,26,12,49,15],'shadow',2,rivets([[x+6,32],[x+6,70]],41))
    block('防撞垫'+x,[x===25?37:380,33,26,3,37,11],'graphite')
    block('端盖'+x,[x,41,41,12,22,2],'metal')
  }
  for(const y of [34,59]){
    block('导轨'+y,[40,y,26,340,10,4],'metal')
    block('滑面'+y,[40,y+2,30,340,6,2],'ivory')
  }
  // The pointer aligns with the far edge of the ruler. Its point and all
  // 51 marks use the same horizontal position and height in world space.
  const ticks=k.topTicks(L,L+span,span/50,5,81,28,[6,14],P)
  const labels=spec.kind==='ratio' ? ['0%','50%','100%'] :
    labelTicks(spec.min,spec.max).marks
  const rule=k.lineSvg(ticks.minor,{tone:'lo'})+k.lineSvg(ticks.major,{tone:'hi'})+
    k.dotsSvg(Array.from({length:11},(_,i)=>k.iso([L+i*30,95,28],P)),{size:1.55,tone:'lo'})+
    rivets([[34,95],[386,95]],28)+
    labels.map((text,i)=>
      k.faceTextSvg(k.topMatrix([L+150*i,106],28,P),text,{size:Math.min(10,75/text.length),anchor:'middle'})).join('')
  block('标尺',[22,81,26,376,30,2],'ivory',2,rule)
  // One assembled moving group, on two fixed runners.
  const fixed=parts.length
  for(const y of [34,59])block('轴瓦'+y,[L-13,y,32,26,10,3],'graphite',1.2)
  block('滑座',[L-16,30,35,32,43,4],'metal',2,rivets(k.corners({x:L-16,y:30,w:32,d:43},4),39))
  block('夹板',[L-12,37,39,24,28,2],'shadow',2)
  block('柄座',[L-10,39,41,20,24,3],'ivory',2)
  block('推柄',[L-8,40,44,16,22,6],'metal',2)
  for(let x=-6;x<=6;x+=3)block('滚花'+x,[L+x-.75,41,50,1.5,20,1.5],'shadow',.5)
  block('指针架',[L-5,71,28,10,2,7],'shadow')
  block('尖端',[L-5,73,27.15,10,8,.85],'accent',0,'',true)
  const bed=parts.slice(0,fixed),car=parts.slice(fixed)
  // Check the whole linear sweep. The swept bounds of this rigid assembly
  // are exact along x for the axis-aligned parts, conservative for the needle.
  for(const part of car){
    const [x,y,z,w,d,h]=part.box
    for(const host of bed){
      const [u,v,b,a,c,f]=host.box
      if(Math.min(x+w+span-u,u+a-x,y+d-v,v+c-y,z+h-b,b+f-z)>1e-7)
        throw Error('行程中碰撞 '+host.name+' / '+part.name)
    }
  }
  const poses=states.map(s=>{
    const dx=s.fraction*span
    const placed=car.map(p=>({...p,box:[p.box[0]+dx,...p.box.slice(1)]}))
    audit([...bed,...placed],P)
    const [x,y]=k.axisVector(P,[dx,0,0])
    return {move:'translate('+x.toFixed(4)+' '+y.toFixed(4)+')',fraction:s.fraction}
  })
  // All moving parts ride on top. No raised stop crosses the group.
  const ordered=audit(parts,P)
  const carriage=ordered.filter(p=>car.includes(p)).map(p=>p.svg).join('')
  const extra=spec.kind==='scale' && labelTicks(spec.min,spec.max).labels.some(s=>s.length>10)
  const values=extra?labelTicks(spec.min,spec.max).labels:[]
  const index=values.map((v,i)=>'<text x="400" y="'+(365+i*30)+'" font-family="sans-serif" font-size="20" text-anchor="middle" fill="#1a3845">'+i*5+'　=　'+v+'</text>').join('')
  const footer=extra?'<rect x="0" width="800" y="340" height="108" fill="#f2f6f3"/>'+index:''
  const body=draw(bed,P)+'<g data-slide="" transform="'+poses[0].move+'">'+carriage+'</g>'+footer
  return {body,parts:parts.length,poses,height:extra?448:362}
}
