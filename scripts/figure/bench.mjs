// Positive x, y and z point toward the observer. Hardware uses solid, axis-aligned
// extrusions, with recessed and embossed face details drawn on the matching plane.
import * as k from './vendor/anatomy.mjs'
const EPS=1e-7
const axes=[0,1,2]
function before(a,b,ray) {
  // A parallel ray intersects a first and b later iff these three open
  // intervals of positive travel share a point. Do not sort only by centre.
  const lo=axes.map(i=>(b[i]-a[i]-a[i+3])/ray[i])
  const hi=axes.map(i=>(b[i]+b[i+3]-a[i])/ray[i])
  return Math.max(0,...lo)+EPS<Math.min(...hi)
}
export function audit(parts,P={azimuth:64,elevation:28,scale:1}) {
  if(!parts.length) throw Error('缺少器件')
  const {sinA,cosA,sinE,cosE}=k.cameraOf(P)
  const ray=[cosA*cosE,sinA*cosE,sinE]
  const n=parts.length
  const edges=parts.map(()=>[]), incoming=parts.map(()=>0), touches=parts.map(()=>[])
  const ground=[],names=new Set()
  function order(i,j){edges[i].push(j);incoming[j]++}
  for(let i=0;i<n;i++){
    const {name,box:a}=parts[i]
    if(!name||names.has(name))throw Error('重复或未命名的部件')
    names.add(name)
    if(a.length!==6||a.some(v=>!Number.isFinite(v))||a[2]<0||a.slice(3).some(x=>x<=0))
      throw Error('尺寸错误 '+name)
    if(a[2]===0)ground.push(i)
    for(let j=0;j<i;j++){
      const b=parts[j].box
      const overlap=axes.map(t=>Math.min(a[t]+a[t+3],b[t]+b[t+3])-Math.max(a[t],b[t]))
      if(Math.min(...overlap)>EPS)throw Error('器件相交 '+name+' / '+parts[j].name)
      if(Math.min(...overlap)>-EPS && overlap.filter(v=>v>EPS).length===2){
        touches[i].push(j);touches[j].push(i)
      }
      if(before(a,b,ray))order(i,j)
      if(before(b,a,ray))order(j,i)
    }
  }
  const connected=new Set(ground)
  for(const i of connected)for(const j of touches[i])connected.add(j)
  if(connected.size!==n)throw Error('悬空 '+parts.find((_,i)=>!connected.has(i)).name)
  const queue=[],sorted=[]
  incoming.forEach((v,i)=>{if(!v)queue.push(i)})
  for(const i of queue){
    sorted.push(parts[i])
    for(const j of edges[i])if(--incoming[j]===0)queue.push(j)
  }
  if(sorted.length!==n)throw Error('遮挡关系成环，需要拆分几何体')
  return sorted
}
export function bench(w,d,h,elevation,azimuth=66) {
  const P=k.fitProjection(k.boxCorners({x:0,y:0,w,d},0,h),800,362,{pad:28,azimuth,elevation})
  const parts=[]
  function block(name,box,style='metal',r=0.8,inside='',tip=false) {
    const [x,y,z,w,d,h]=box
    const shape=tip?k.extrude([[x,y],[x+w,y],[x+w/2,y+d]],z,h,P):
      k.slabOf({x,y,w,d,r},z,h,P,4,Math.min(.62,h*.22,w/8,d/8))
    const svg=k.solidSvg(shape,{className:style,inner:inside})
    parts.push({name,box,svg})
  }
  const outline=(plan,z)=>k.lineSvg(k.planOutline(plan,z,P),{tone:'faint'})
  function rivets(points,z){
    const dots=points.map(([x,y])=>k.iso([x,y,z],P))
    return k.dotsSvg(dots,{size:2.6,tone:'lo'})+k.dotsSvg(dots,{size:1,tone:'hi'})
  }
  function base(label,width,depth) {
    k.corners({x:0,y:0,w:width,d:depth},16).forEach(([x,y],i)=>{
      block('脚垫'+i,[x-9,y-7,0,18,14,2],'graphite',3)
      block('绝缘座'+i,[x-8,y-6,2,16,12,4],'shadow',2)
    })
    block('机壳底',[0,0,6,width,depth,4],'shadow',5)
    block('封边',[.5,.5,10,width-1,depth-1,1],'graphite',4.5)
    block('主体',[0,0,11,width,depth,12],'metal',5,
      k.lineSvg(k.sideSeam({x:0,y:0,w:width,d:depth,r:5},14,P,4),{tone:'lo'}))
    const top={x:0,y:0,w:width,d:depth,r:5}
    block('台板',[0,0,23,width,depth,3],'ivory',5,outline(k.insetPlan(top,3),26)+rivets(k.corners(top,8),26))
    const left=width>400?53:15
    const plate={x:left,y:7,w:63,d:13,r:1.5}
    block('铭牌',[left,7,26,63,13,.8],'shadow',1.5,outline(k.insetPlan(plate,1),26.8)+
      k.faceTextSvg(k.topMatrix([left+31.5,16],26.8,P),label,{size:6,anchor:'middle'})+
      rivets([[left+4,13.5],[left+59,13.5]],26.8))
    return left+plate.w
  }
  return {P,parts,block,base,outline,rivets}
}
export function draw(parts,P) {
  const sorted=audit(parts,P)
  return sorted.map(p=>p.svg).join('')
}
