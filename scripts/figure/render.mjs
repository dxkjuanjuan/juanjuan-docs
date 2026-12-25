import {readFileSync} from 'node:fs'
import {scenes} from './scenes.mjs'
import {titles} from './principles.mjs'
import {chart} from './threshold.mjs'
import {compile} from './model.mjs'
import {switchboard,indicator} from './instruments.mjs'
const read=file=>readFileSync(new URL(file,import.meta.url),'utf8').trim()
const notice=read('vendor/LICENSE')
const art=read('art.css')
export const css=read('figure.css')+'\n'+art
export const js=read('use.js')
const esc=text=>String(text).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
export function render(spec,{dark=false}={}){
 const {states,legend}=compile(spec)
 const threshold=spec.kind==='threshold'
 const {parts,body,poses,height=362}=threshold?chart(spec,states):spec.ports?switchboard(spec,states):titles[spec.kind]?scenes(spec,states):indicator(spec,states)
 const first=states[0],line=first.name+'　'+first.readout
 const desc=esc(line+'。'+first.explanation+' '+legend)
 const frame='<svg class="jf-object" role="img" aria-label="'+desc+'" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 '+height+'">'
 const svg=frame+'<title>'+esc(spec.title)+'</title><desc>'+desc+'</desc><metadata>'+esc(notice)+'</metadata><style>'+art+'</style>'+body+'</svg>'
 const controls=states.map((s,i)=>'<button type="button" aria-pressed="'+(i===0)+'" data-pose="'+esc(JSON.stringify(poses[i]))+'">'+esc(s.name)+'</button>').join('')
 const table=states.map(s=>'<tr><th scope="row">'+esc(s.name)+'</th><td>'+esc(s.readout)+'</td><td>'+esc(s.explanation)+'</td></tr>').join('')
 const title=esc(spec.title),scope=spec.id
 const fragment=`<div class="jj-fig" data-jj-figure="${scope}" data-position="0" data-ink="${dark?'dark':'paper'}" role="group" aria-label="${title}">
<!-- ${notice} -->
<div class="jf-head"><span class="jf-type">${esc(spec.mode)}　·　${titles[spec.kind]|| (threshold?'均值与门槛':spec.ports?'端口观察台':'游标比较仪')}</span>
<strong class="jf-title">${title}</strong><div class="jf-question">${esc(spec.question)}</div></div>
<div class="jf-window" role="region" aria-label="器件图，可用放大键查看局部">${frame+body}</svg></div>
<div class="jf-legend">${esc(legend)}</div>
<div class="jf-tray"><div class="jf-controls" role="group" aria-label="切换条件。可以使用左右键，Home 和 End 回到首尾">${controls}<button type="button" class="jf-zoom" aria-pressed="false">放大细看</button></div>
<div role="status" aria-atomic="true"><strong class="jf-value"><span>${esc(first.name)}</span> <span>${esc(first.readout)}</span></strong><div class="jf-explain">${esc(first.explanation)}</div></div><div class="jf-limit">${esc(spec.limit)}</div></div>
<details class="jf-more" open><summary>逐项对照表</summary><table class="jf-rows" aria-label="${title}各状态读数"><thead><tr><th scope="col">条件</th><th scope="col">读数</th><th scope="col">如何判断</th></tr></thead><tbody>${table}</tbody></table></details>
<div class="jf-source">依据　${esc(spec.source)}</div></div>`
 const html=`<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title}</title><style>
body{margin:0;padding:min(3vw,32px);background:${dark?'#0d202c':'#f0f1ec'}}main{max-width:800px;margin:auto}@page{size:A4;margin:18mm}
${css}</style></head><body><main>${fragment}</main><script>${js}</script></body></html>`
 const report={id:scope,kind:spec.kind,title:spec.title,source:spec.source,mode:spec.mode,question:spec.question,legend,limit:spec.limit,parts,intersections:parts===null?null:0,states,poses}
 return {html,fragment,svg,report,js,css}
}
