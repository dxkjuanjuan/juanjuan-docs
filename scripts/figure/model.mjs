// Inputs are data only. Generate every accessible state before producing any markup.
import {principles,guide,titles} from './principles.mjs'
export const kinds = ['switch', 'bundle', 'scale', 'ratio', 'threshold',...Object.keys(titles)]
const common = ['id','kind','title','source','mode','question','limit']
function ensure(ok, why) { if (!ok) throw new Error(why) }
function fields(o, keys) {
  ensure(o && typeof o==='object' && !Array.isArray(o) &&
    Object.keys(o).length===keys.length && keys.every(k=>Object.hasOwn(o,k)),
    '核对字段，必须且仅包括 '+keys.join('、'))
}
function label(x, max=100) {
  ensure(typeof x==='string' && x===x.trim() && x.length>0 && x.length<=max &&
    !/[\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/u.test(x),
    '文字缺失、过长或含不可见字符')
  return x
}
function list(a,min=2,max=24) {
  ensure(Array.isArray(a) && a.length>=min && a.length<=max &&
    Array.from(a).every(x=>x!==undefined), '条目数量应为 '+min+' 到 '+max)
  return a
}
function unique(a) { ensure(new Set(a).size===a.length,'同一列有重复值') }
function count(x,min,max=1e9) {
  ensure(Number.isSafeInteger(x)&&x>=min&&x<=max,'整数超出范围')
  return x
}
function number(x) {
  ensure(Number.isFinite(x)&&Math.abs(x)<=1e12,'数值无效或超出范围')
  return x
}
function rows(a, keys) {
  list(a)
  for (const r of a) { fields(r,['name',...keys]); label(r.name,30) }
  unique(a.map(r=>r.name))
}
function ratio({rows:a,basis}) {
  ensure(['compare','disjoint','events'].includes(basis),'需指定只对比、互斥分组或按观测次数合并')
  rows(a,['part','total'])
  const all={name:'合并',part:0,total:0}
  for (const r of a) {
    count(r.part,0,count(r.total,1))
    ensure(r.name!==all.name,'合并是保留名称')
    all.part+=r.part
    all.total+=r.total
  }
  return (basis==='compare'?a:[...a,all]).map(({name,part,total},i)=>{
    const fraction=part/total
    const precise=(part*10000)%total===0
    // Counts stay integral, including half-way percentage ties.
    const hundredths=Math.floor((part*20000+total)/(2*total))
    const readout=part+' / '+total+(precise?' = ':' ≈ ')+(hundredths/100)+'%'
    const explanation=i===a.length
      ? '把各组的分子相加得 '+part+'，分母相加得 '+total+'。'+(basis==='events'?'分母为观测次数，同一对象可以出现多次。':'按互斥分组计算，须确认每个对象只计一次。')
      : (basis==='events'?'共观测 '+total+' 次，其中 '+part+' 次符合条件。':'这一组分母为 '+total+'，分子为 '+part+'。')+'标尺全长代表本组的 100%。'
    return {name,part,total,fraction,readout,explanation}
  })
}
// Use fixed-point integers for positions, midpoints and ten equal divisions.
// Numeric input stays within 12 decimal places. Do not round off a distinct tick.
function scaled(x) {
  const [s,e]=number(x).toString().split('e')
  const [whole,digits='']=s.split('.')
  const powers=12+Number(e||0)-digits.length
  ensure(powers>=0,'刻度值精度超过 12 位小数，请更换单位或扣除基准值')
  return BigInt(whole+digits)*10n**BigInt(powers)
}
function decimal(v) {
  const s=(v<0n?-v:v).toString().padStart(14,'0')
  const tail=s.slice(-13).replace(/0+$/,'')
  return (v<0n?'-':'')+s.slice(0,-13)+(tail?'.'+tail:'')
}
export function ticks(min,max) {
  const a=scaled(min),b=scaled(max)
  const labels=[10n*a,5n*(a+b),10n*b].map(decimal)
  const marks=labels.every(s=>s.length<=10)?labels:['0','5','10']
  return {labels,marks,step:decimal(b-a)}
}
function scale({min,max,unit,rows:a}) {
  ensure(number(max)>number(min),'刻度范围应递增')
  label(unit,15)
  rows(a,['value'])
  return a.map(({name,value})=>{
    ensure(number(value)>=min && value<=max,'读数不在量程内')
    const fraction=Number(scaled(value)-scaled(min))/Number(scaled(max)-scaled(min))
    return {name,value,fraction,readout:value+' '+unit,
      explanation:'左端是 '+min+' '+unit+'，右端是 '+max+' '+unit+'。游标尖端对准从左起约 '+Number((fraction*100).toFixed(2))+'% 的位置。'}
  })
}
const rules = new Map([
  ['lt',['小于','le',d=>d<0n]],['le',['小于或等于','lt',d=>d<=0n]],
  ['gt',['大于','ge',d=>d>0n]],['ge',['大于或等于','gt',d=>d>=0n]]
])
function compare(spec){
  const {rows:a,threshold:t,min,max,rule,unit}=spec
  const points=scale(spec)
  ensure(rules.has(rule) && number(t)>=min && t<=max,'门槛或条件无效')
  ensure(unit.length<=6 && a.length<=8 && a.every(r=>r.name.length<=8 && r.name!=='平均值') &&
    [min,max,t,...a.map(r=>r.value)].every(x=>String(x).length<=10),'请缩短标签或转换量纲')
  const total=a.reduce((sum,r)=>sum+scaled(r.value),0n)
  const n=BigInt(a.length), delta=total-n*scaled(t)
  const rawTotal=decimal(10n*total)
  const mean=total%n===0n?decimal(10n*(total/n)):rawTotal+' / '+n
  const fraction=Number(total-n*scaled(min))/Number(n*(scaled(max)-scaled(min)))
  const ref=Number(scaled(t)-scaled(min))/Number(scaled(max)-scaled(min))
  const relationship=delta===0n?'等于':delta<0n?'小于':'大于'
  const gap=delta<0n?-delta:delta
  const offset=gap%n===0n?decimal(10n*(gap/n)):decimal(10n*gap)+' / '+n
  const warning=delta!==0n && Math.abs(fraction-ref)*374<12 ?
    ' 平均值和门槛在图上很难分辨，实际相差 '+offset+' '+unit+'。请按数字判断。':''
  const numbers=a.map(r=>r.value<0?'('+r.value+')':String(r.value)).join(' + ')
  return [rule,rules.get(rule)[1]].map((key,i)=>{
    const [verb,,passes]=rules.get(key),accepted=passes(delta)
    const name=(i?'改作':'原条件')+' · '+verb+' '+t+' '+unit
    const readout='平均值 '+mean+' '+unit+'，'+(accepted?'符合':'不符合')
    const calc=total%n===0n?rawTotal+' ÷ '+n+' = '+mean:'平均值为 '+mean
    const explanation=numbers+' = '+rawTotal+'。'+calc+'，'+relationship+'门槛。'+
      (delta===0n ? (accepted?'相等也计入。':'相等不计入。') :
        '是否包含相等不影响本组结果。')+warning
    return {name,readout,explanation,accepted,points,mean,fraction,ref,offset,close:!!warning}
  })
}
function machine(ports) {
  list(ports,2,8)
  ports.forEach(p=>label(p,18))
  unique(ports)
}
function learn({ports,frames}) {
  machine(ports)
  const known=new Map()
  return list(frames).map((frame,i)=>{
    const [from,to]=list(frame,2,2)
    ensure(ports.includes(from)&&ports.includes(to)&&from!==to,'收发双方须是两个不同的已接设备')
    const input=ports.indexOf(from)+1
    known.set(from,input)
    const outputs=known.has(to)?[known.get(to)]:ports.map((_,i)=>i+1).filter(p=>p!==input)
    const entries=[...known.entries()]
    return {name:(i+1)+' · '+from+' 发给 '+to,input,outputs,entries,
      readout:input+' 口收，'+outputs.join('、')+' 口送出',
      explanation:(known.has(to)?'查到 '+to+' 所在的端口，只发往该口。':'还没学到 '+to+'，发往同组其余可转发端口。')+
        ' 当前记录为 '+entries.map(([name,n])=>name+' 在 '+n+' 口').join('，')+'。'}
  })
}
function bundle({ports,speed,minimum,maximum,rows:a}) {
  machine(ports)
  count(speed,1)
  count(minimum,1,count(maximum,1,ports.length))
  rows(a,['up'])
  return a.map(({name,up})=>{
    list(up,0,ports.length).forEach(i=>count(i,1,ports.length))
    unique(up)
    const ready=[...up].sort((a,b)=>a-b)
    const live=up.length>=minimum
    const active=live?ready.slice(0,maximum):[]
    const standby=live?ready.slice(maximum):[]
    const capacity=speed*active.length
    const indexes=items=>items.length?items.join('、')+' 口':'无'
    return {name,up:ready,active,standby,capacity,
      readout:'转发 '+indexes(active)+'，合计上限 '+capacity+' Mbit/s',
      explanation:'可用 '+indexes(ready)+'。'+(live?'备用 '+indexes(standby)+'。'+active.length+' × '+speed+' = '+capacity+' Mbit/s。':'可用数小于下限 '+minimum+'，逻辑口停用。')}
  })
}
export function compile(spec) {
  const options = new Map([
    ...principles({rows,count,ensure,machine,list,unique}),
    ['switch', [['ports','frames'],learn]],['bundle',[['ports','speed','minimum','maximum','rows'],bundle]],
    ['threshold',[['min','max','threshold','rule','unit','rows'],compare]],
    ['scale',[['min','max','unit','rows'],scale]],['ratio',[['basis','rows'],ratio]]
  ])
  ensure(options.has(spec?.kind),'请选择 '+kinds.join('、'))
  const [keys,make]=options.get(spec.kind)
  fields(spec,[...common,...keys])
  for(const k of common) label(spec[k],k==='title'?60:220)
  ensure(/^[a-z][a-z0-9-]{0,39}$/.test(spec.id),'标识符无效')
  ensure(['教学示例','材料摘录','实测记录','模拟结果'].includes(spec.mode),'请说明资料性质')
  const states=make(spec)
  let legend=guide(spec)
  if(spec.kind==='switch') legend='从左到右为 '+spec.ports.join('、')+'。上排小灯标入口，下排长灯标出口。按顺序回放，每一步都从此前的记录继续。'
  if(spec.kind==='bundle') legend='从左到右为 '+spec.ports.join('、')+'。上排亮代表可用，下排亮代表已选中。按口号从小到大选，至少 '+spec.minimum+' 条，至多 '+spec.maximum+' 条。'
  if(spec.kind==='scale') {
    const {labels:[a,m,b],step}=ticks(spec.min,spec.max)
    legend='第 0、5、10 大格分别是 '+a+'、'+m+'、'+b+' '+spec.unit+'。每大格 '+step+' '+spec.unit+'。'
  }
  if(spec.kind==='threshold') legend=spec.rows.map(r=>r.name+' '+r.value+' '+spec.unit).join('，')+
    '。圆点是各次原值，菱形是算术平均，竖虚线是门槛。只拿平均值作判断。'
  if(spec.kind==='ratio') legend='从左往右读游标尖端。全长代表 100%，一大格是 10 个百分点，小格是 2 个百分点。'
  return {states,legend}
}
