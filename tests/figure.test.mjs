import {test} from 'node:test'
import assert from 'node:assert/strict'
import {existsSync,readFileSync} from 'node:fs'
const root=new URL(existsSync(new URL('../SKILL.md',import.meta.url))?'../':'../skills/juanjuan-docs/',import.meta.url)
const dir=new URL('scripts/figure/',root)
const model=async()=>import(new URL('model.mjs',dir))
const avg=JSON.parse(readFileSync(new URL('assets/figures/threshold.json',root),'utf8'))
test('报告门槛图按精确算术比较整组均值，同时标明原条件与对照',async()=>{
 const {render}=await import(new URL('render.mjs',dir))
 const same=render(avg),[a,b]=same.report.states
 assert.equal(a.accepted,false)
 assert.equal(b.accepted,true)
 assert.match(a.name,/原条件/)
 assert.match(b.name,/改作/)
 assert.match(a.readout,/12/)
 assert.match(a.explanation,/24/)
 const close=render({...avg,threshold:60,min:0,max:100,rows:[{name:'西侧点',value:60.000001},{name:'东侧点',value:60.000003}]})
 const visible=svg=>Array.from(svg.matchAll(/<text [^>]+>([^<]+)<\/text>/g),m=>m[1]).join(' ')
 assert.match(visible(same.svg),/小于 12.*不符合.*小于或等于 12.*符合/)
 assert.match(visible(close.svg),/0.000002/)
 assert.match(close.report.states[0].explanation,/0.000002/)
 assert.match(close.report.legend,/西侧点.*60.000001.*东侧点.*60.000003/)
 assert.match(close.svg,/<desc>.*西侧点.*60.000001/)
 const [p,q]=render({...avg,min:0,max:1,rows:[{name:'甲',value:.1},{name:'乙',value:.2}],threshold:.15,rule:'gt'}).report.states
 assert.equal(p.accepted,false)
 assert.equal(q.accepted,true)
 const mixed=render({...avg,rule:'le',rows:[...avg.rows,{name:'第三轮',value:13}]}).report.states
 assert.equal(mixed[0].accepted,false)
 assert.equal(mixed[1].accepted,false)
 assert.match(mixed[0].explanation,/37/)
 for(const patch of [{threshold:-2},{rule:'='},{rule:'__proto__'},{rows:[{name:'同学',value:112},avg.rows[0]]}])
   assert.throws(()=>render({...avg,...patch}))
})
const [counts,meter,learn,links]=[
  {
    "id": "counts",
    "kind": "ratio",
    "basis": "disjoint",
    "source": "课堂设例，表 1 第 1 至 2 行",
    "question": "把两批合起来，含量会如何变化？",
    "mode": "教学示例",
    "title": "从两批数据读合计",
    "limit": "这里每件只计一次，两批没有重复件。",
    "rows": [
      {
        "name": "甲组",
        "part": 9,
        "total": 10
      },
      {
        "name": "乙组",
        "part": 18,
        "total": 30
      }
    ]
  },
  {
    "source": "课堂设例，表 1 第 1 至 2 行",
    "question": "哪班高于 0 ℃？",
    "mode": "教学示例",
    "title": "温度记录",
    "limit": "只有两次读数，不能推出全天最高温。",
    "id": "meter",
    "kind": "scale",
    "unit": "℃",
    "min": -20,
    "max": 30,
    "rows": [
      {
        "name": "早班",
        "value": -10
      },
      {
        "name": "午班",
        "value": 20
      }
    ]
  },
  {
    "source": "课堂设例，表 1 第 1 至 2 行",
    "question": "从左往右数，发送指示落在哪几个口？",
    "mode": "教学示例",
    "title": "同一帧为何去了两个口",
    "limit": "同组内，省略线缆。两个指示分别代表收和送，并非真实交换机灯语。",
    "id": "learn",
    "kind": "switch",
    "ports": [
      "A",
      "B",
      "C"
    ],
    "frames": [
      [
        "A",
        "B"
      ],
      [
        "B",
        "A"
      ],
      [
        "A",
        "B"
      ]
    ]
  },
  {
    "source": "课堂设例，表 1 第 1 至 2 行",
    "question": "断开一个工作口，还剩多少？",
    "mode": "教学示例",
    "title": "备用接替",
    "limit": "只表示指定优先顺序下的合计速率上限。",
    "id": "links",
    "kind": "bundle",
    "ports": [
      "甲",
      "乙",
      "丙"
    ],
    "speed": 1000,
    "maximum": 2,
    "minimum": 1,
    "rows": [
      {
        "name": "起初",
        "up": [
          1,
          2,
          3
        ]
      },
      {
        "name": "甲中断",
        "up": [
          2,
          3
        ]
      },
      {
        "name": "再断开乙",
        "up": [
          3
        ]
      },
      {
        "name": "全断",
        "up": []
      }
    ]
  }
]
test('比率合并保留分母且不平均百分数，刻度支持负数',async()=>{
 const {compile}=await model()
 const a=compile(counts).states
 assert.deepEqual(a.map(s=>[s.part,s.total,s.fraction]),[[9,10,.9],[18,30,.6],[27,40,.675]])
 assert.match(a.at(-1).readout,/67.5%/)
 assert.deepEqual(compile(meter).states.map(s=>s.fraction),[.2,.8])
 const extreme={...meter,rows:[{name:'最低',value:-20},{name:'最高',value:30}]}
 assert.deepEqual(compile(extreme).states.map(s=>s.fraction),[0,1])
 const b={...counts,rows:[{name:'一组',part:0,total:3},{name:'二组',part:3,total:3}]}
 assert.deepEqual(compile(b).states.map(s=>s.fraction),[0,1,.5])
})
test('同源学习、目的查表，未知和已知，按历史折返时不串状态',async()=>{
 const {compile}=await model()
 const s=compile(learn).states
 assert.deepEqual(s.map(x=>x.input),[1,2,1])
 assert.deepEqual(s.map(x=>x.outputs),[[2,3],[1],[2]])
 assert.deepEqual(s.map(x=>x.entries),[[['A',1]],[['A',1],['B',2]],[['A',1],['B',2]]])
 assert.deepEqual(compile({...learn,frames:[['C','A'],['A','C']]}).states[1].outputs,[3])
})
test('聚合最大成员、备用补位、最小数停用，链路速率不等于单流速度',async()=>{
 const {compile}=await model()
 const s=compile(links).states
 assert.deepEqual(s.map(x=>x.active),[[1,2],[2,3],[3],[]])
 assert.deepEqual(s.map(x=>x.capacity),[2000,2000,1000,0])
 assert.deepEqual(s.map(x=>x.standby),[[3],[],[],[]])
 const stopped=compile({...links,minimum:2}).states[2]
 assert.equal(stopped.capacity,0)
 assert.deepEqual(stopped.active,[])
 assert.deepEqual(stopped.standby,[])
})
test('材料缺项、错列、非有限、重复值、非法联机、规模越界和未知字段不产图',async()=>{
 const {compile}=await model()
 for(const spec of [null,{}, {...meter,source:'  '},{...learn,mode:'通过验证'}, {...meter,extra:true},
   {...meter,max:meter.min},{...meter,max:19},{...meter,max:Infinity},{...meter,unit:''},
   {...meter,rows:[...meter.rows,{name:'午班',value:10}]},{...meter,rows:[{name:'a',value:null},meter.rows[1]]},
   {...counts,rows:[{name:'a',part:3,total:1},counts.rows[0]]},
   {...counts,rows:[{name:'a',part:0,total:0},counts.rows[0]]},
   {...counts,rows:[{name:'a',part:0,total:1.1},counts.rows[0]]},
   {...learn,ports:['A','A']},{...learn,frames:[['A','Z']]},{...learn,frames:[['B','B']]},
   {...links,maximum:7},{...links,minimum:3},{...links,speed:0},
   {...links,rows:[links.rows[1],{name:'超限',up:[4]}]},
   {...links,rows:[links.rows[1],{name:'重复',up:[1,1]}]}, {...links,id:'x" y'}])
    assert.throws(()=>compile(spec))
})
test('渲染器把数值、器件、文字、读数、打印表和可回退的静态图绑定在同一状态',async()=>{
 const {render}=await import(new URL('render.mjs',dir))
 for(const spec of [meter,counts,learn,links]){
   const {html,svg,fragment,report,css,js}=render(spec)
   assert.ok(report.parts>=40)
   assert.equal(report.intersections,0)
   assert.match(svg,/^<svg/)
   assert.match(svg,/Copyright \(c\) 2026 Ryan/)
   assert.ok(css.includes('prefers-reduced-motion') && css.includes('@media print'))
   assert.ok(js.includes('aria-pressed'))
   assert.match(fragment,/<table/)
   assert.ok(html.includes(fragment))
   assert.ok(!/<(?:img|script|iframe)[^>]*\bsrc=|<link\b/i.test(html))
   for(const s of report.states) assert.ok(fragment.includes(s.readout))
 }
 const malicious=render({...meter,source:'来源 </script><script>alert(1)</script> & 记录'}).html
 assert.ok(!malicious.includes('<script>alert(1)</script>'))
})
test('物理布局拒绝重复名、穿透和悬空器件',async()=>{
 const {audit}=await import(new URL('bench.mjs',dir))
 const plate={name:'台座',box:[0,0,0,8,10,2]}
 const part={name:'标尺',box:[1,1,2,6,8,1]}
 assert.doesNotThrow(()=>audit([plate,part]))
 for(const box of [[1,1,1,2,2,3],[1,1,3,2,2,3],[1,1,2,0,1,3]])
   assert.throws(()=>audit([plate,{...part,box}]))
 assert.throws(()=>audit([plate,{...part,name:'台座'}]))
})
test('2 到 8 口都能画，末口信号正确',async()=>{
 const {render}=await import(new URL('render.mjs',dir))
 for(let n=2;n<=8;n++){
   const ports=Array.from({length:n},(_,i)=>'P'+(i+1))
   const net=render({...learn,ports,frames:[[ports[0],ports.at(-1)],[ports.at(-1),ports[0]]]})
   assert.ok(net.report.poses[0].lit.includes('2-'+n))
   assert.ok(net.report.poses[1].lit.includes('1-'+n))
   const agg=render({...links,ports,rows:[{name:'末口',up:[n]},{name:'中断',up:[]}]})
   assert.ok(agg.report.poses[0].lit.includes('2-'+n))
 }
})
test('重复观测按次，互斥批次按件，未知口径不合并',async()=>{
 const {compile}=await model()
 const rows=[{name:'第一次',part:3,total:4},{name:'第二次',part:4,total:4}]
 const s=compile({...counts,basis:'events',rows}).states.at(-1)
 assert.match(s.readout,/87.5%/)
 assert.match(s.explanation,/观测次数/)
 for(const row of compile({...counts,basis:'events',rows}).states)assert.doesNotMatch(row.explanation,/个对象/)
 assert.doesNotMatch(s.explanation,/每个对象只计一次/)
 assert.equal(compile({...counts,basis:'compare',rows}).states.length,2)
 assert.throws(()=>compile({...counts,basis:'不清楚'}))
})
test('窄量程的三处数值在图面或图例中足以复原，两端和中值不同',async()=>{
 const {render}=await import(new URL('render.mjs',dir))
 for(const [min,max,middle,step] of [[1.000000000001,1.000000000002,'1.0000000000015','0.0000000000001'],
   [10000000000,10000000000.0625,'10000000000.03125','0.00625']]){
   const out=render({...meter,min,max,rows:[{name:'a',value:min},{name:'b',value:max}]})
   for(const k of [min,max,middle,step])assert.ok(out.report.legend.includes(String(k)))
   for(const k of [min,max,middle])assert.ok(out.svg.includes(String(k)))
   assert.equal(new Set([...out.svg.matchAll(/<text [^>]+>([^<]+)<\/text>/g)].map(x=>x[1])).size,7)
 }
})
