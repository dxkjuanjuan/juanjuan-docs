'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const {existsSync}=require('node:fs')
const path=require('node:path')
const root=path.resolve(__dirname,'..')
const base=existsSync(path.join(root,'SKILL.md'))?root:path.join(root,'skills','juanjuan-docs')
const {cycle}=require(path.join(base,'assets/review/rehearse.js'))
test('one pass covers every topic without replacement and can start locally',()=>{
 const q=cycle(['a','b','c','d'],()=>0)
 assert.deepEqual(q.draw('c'),{id:'c',variant:false})
 assert.equal(q.queueAgain(),true)
 assert.equal(q.queueAgain(),false)
 const [a,b,again,d]=Array.from({length:4},()=>q.draw())
 assert.deepEqual(again,{id:'c',variant:true})
 assert.notEqual(a.id,b.id)
 assert.deepEqual([a.id,b.id,d.id].sort(),['a','b','d'])
 assert.ok(!a.variant&&!b.variant&&!d.variant)
})
test('two attempts on one topic are separated when possible',()=>{
 const q=cycle(['a','b','c'],()=>0.5)
 const a=q.draw()
 q.queueAgain()
 const b=q.draw()
 q.queueAgain()
 const c=q.draw()
 q.queueAgain()
 assert.deepEqual([a,b,c].map(({id})=>id).sort(),['a','b','c'])
 for(const card of [a,b,c])assert.deepEqual(q.draw(),{...card,variant:true})
})
test('a changed question can itself be retried without opening its answer',()=>{
 const q=cycle(['only'])
 assert.equal(q.queueAgain(),false)
 for(let i=0;i<10;i++){
  assert.deepEqual(q.draw(),{id:'only',variant:i%2===1})
  assert.equal(q.queueAgain(),true)
 }
})
test('crossing rounds does not repeat the same question when alternatives exist',()=>{
 const q=cycle(['a','b','c','d'],()=>0)
 for(let j=0;j<10;j++){
  const first=q.draw()
  const rest=Array.from({length:3},()=>q.draw())
  assert.equal(new Set([first,...rest].map(x=>x.id)).size,4)
  assert.ok([first,...rest].every(x=>x.variant===(j%2===1)))
 }
})
test('malformed topic keys and missing first topic fail early',()=>{
 for(const a of [[],['a','a'],['x',' '],[7]])assert.throws(()=>cycle(a))
 const q=cycle(['a'])
 assert.throws(()=>q.draw('b'))
})
test('asking to retry every card must never hide the rest of the syllabus',()=>{
 for(let n of [2,3,4,8,24]){
   for(const r of [0,0.2,0.99]){
     const ids=Array.from({length:n},(_,i)=>String(i)),q=cycle(ids,()=>r)
     const got=new Map(),history=[]
     for(let i=0;i<3*n;i++){
       const gotCard=q.draw()
       assert.ok(!history.slice(-Math.min(2,n-1)).includes(gotCard.id),'too soon '+n+' at '+i)
       history.push(gotCard.id)
       assert.notEqual(got.get(gotCard.id),gotCard.variant)
       got.set(gotCard.id,gotCard.variant)
       assert.equal(q.queueAgain(),true)
     }
     assert.equal(got.size,n)
   }
 }
})
test('a retry at a round boundary also consumes the next regular slot for that topic',()=>{
 const q=cycle(['A','B','C'],()=>.999)
 const seq=Array.from({length:10},(_,i)=>{const {id}=q.draw();if(i===2)q.queueAgain();return id})
 for(let i=1;i<seq.length;i++)assert.notEqual(seq[i-1],seq[i],seq.join(''))
})
