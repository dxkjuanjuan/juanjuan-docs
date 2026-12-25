import test from 'node:test'
import assert from 'node:assert/strict'
import {existsSync, readFileSync} from 'node:fs'
const base=new URL(existsSync(new URL('../SKILL.md',import.meta.url))?'../':'../skills/juanjuan-docs/',import.meta.url)
const {render}=await import(new URL('scripts/figure/render.mjs',base))
const fresh=kind=>JSON.parse(readFileSync(new URL('assets/figures/'+kind+'.json',base),'utf8'))
const group=(kind,params)=>({id:'spec',title:'练习',source:'练习一',mode:'教学示例',question:'会怎样？',limit:'理想条件',kind,...params})
const row=(a,b)=>[{name:'甲',...a},{name:'乙',...b}]
const states=spec=>render(spec).report.states

test('电路空载和并联后都以地为参照，比值和读数可以独立核算',()=>{
 const circuit=group('divider',{vin:12,top:2000,lower:4000,rows:row({load:null},{load:4000})})
 const [a,b]=states(circuit)
 assert.equal(a.volts,8)
 assert.equal(b.volts,6)
 assert.match(b.explanation,/2000 Ω/)
 assert.match(b.readout,/6 V/)
 for(const patch of [{top:0},{lower:-1},{vin:Infinity},{rows:row({load:null},{load:0})}])
   assert.throws(()=>states({...circuit,...patch}))
})
test('力矩用力与垂直力臂的乘积判断，不把力大看成必胜',()=>{
 const rig=group('lever',{rows:row({leftN:4,leftCm:15,rightN:2,rightCm:30},
   {leftN:4,leftCm:15,rightN:2,rightCm:35})})
 const [a,b]=states(rig)
 assert.equal(a.net,0)
 assert.equal(b.net,-10)
 assert.match(b.readout,/右端下沉/)
 assert.throws(()=>states({...rig,rows:[rig.rows[0],{...rig.rows[1],rightCm:-35}]}))
})
test('力臂相差百倍时两只手的圆点和箭头仍然分开',()=>{
 const rig=group('lever',{rows:row({leftN:1,leftCm:1,rightN:1,rightCm:1},
   {leftN:1,leftCm:100,rightN:1,rightCm:1})})
 const {svg}=render(rig)
 for(const frame of svg.split('data-scene="').slice(1)){
   const points=[...frame.matchAll(/<circle cx="([.\d]+)" cy="158" r="([.\d]+)"/g)]
   assert.equal(points.length,2)
   const [[,l,r],[,h,t]]=points
   assert.ok(+l < 400 && +h > 400)
   assert.ok(+h-+l>+r+(+t),'overlapping contact markers')
   assert.ok(+h-+l>=22,'leave clearance for 16-wide arrows and their strokes')
 }
})
test('按 IPv4 最长前缀选择真实面板端口，拒绝非规范网络与同长冲突',()=>{
 const ips=group('router',{ports:['西','东','北'],routes:[['200.0.0.0/8',1],['200.0.0.128/25',2],['200.0.0.129/32',3]],
   rows:row({dest:'200.0.0.129'},{dest:'200.0.0.130'}).concat({name:'丙',dest:'201.0.0.1'})})
 const {report:r}=render(ips)
 assert.deepEqual(r.states.map(s=>s.outputs),[[3],[2],[]])
 assert.deepEqual(r.poses[1].lit,['2-2'])
 assert.equal(states({...ips,routes:[['0.0.0.0/0',2]]})[2].outputs[0],2)
 for(const route of [['200.0.0.1/8',1],['200.0.0.0/33',1],['200.0.0.0/8',4],['0200.0.0.0/8',1],['200.0.0.0/8',2]])
   assert.throws(()=>states({...ips,routes:[...ips.routes,route]}))
})
test('同相余弦每秒取 12 点，2 和 10 Hz 的样本相同，6 Hz 位于折叠边界',()=>{
 const sampler=group('sampling',{rate:12,rows:row({hz:2},{hz:10}).concat({name:'丙',hz:6})})
 const [a,b,c]=states(sampler)
 assert.equal(b.folded,2)
 assert.deepEqual(a.samples,b.samples)
 assert.equal(c.folded,6)
 assert.match(c.explanation,/边界/)
 assert.throws(()=>states({...sampler,rate:0}))
})
test('斜率保留横纵差的方向、垂线和重合点的区别',()=>{
 const graph=group('slope',{x0:2,y0:4,rows:row({x:-1,y:10},{x:2,y:5}).concat({name:'丙',x:2,y:4})})
 const [a,b,c]=states(graph)
 assert.deepEqual([a.dx,a.dy,a.slope],[-3,6,-2])
 assert.equal(b.slope,null)
 assert.match(b.readout,/竖直/)
 assert.match(c.readout,/重合/)
})
for(const kind of ['divider','lever','router','slope','sampling']){
 test(kind+' 真实示例可导出图、表、讲解和各个状态',()=>{
  const spec=fresh(kind),{html,svg,report:r}=render(spec)
  assert.equal(r.states.length,spec.rows.length)
  assert.ok(new Set(r.poses.map(p=>JSON.stringify(p))).size>1)
  assert.doesNotMatch(svg,/NaN|Infinity|undefined|<script/i)
  assert.match(html,/逐项对照表/)
  assert.ok(r.legend.length>20)
  assert.ok(r.states.every(s=>s.explanation.length>14&&s.readout.length>3))
  if(kind!=='router')assert.equal((svg.match(/data-scene="/g)||[]).length,spec.rows.length)
  else assert.equal(r.intersections,0)
  const bad=fresh(kind);bad.rows[0].unexpected=1
  assert.throws(()=>render(bad))
 })
}
