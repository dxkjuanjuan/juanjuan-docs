// Each model has a limited domain. Its numeric states also drive the print table.
export const titles={
  divider:'负载分压',lever:'力矩平衡',router:'路由选择',sampling:'等间隔采样',slope:'两点斜率'
}
const fmt=x=>String(Number(x.toPrecision(7)))
const result=x=>(Number(fmt(x))===x?' = ':' ≈ ')+fmt(x)
export function principles({rows,count,ensure,machine,list,unique}) {
  function divider({vin,top,lower,rows:a}) {
    count(vin,1,1000)
    count(top,1,1000000)
    count(lower,1,1000000)
    rows(a,['load'])
    return a.map(({name,load})=>{
      if(load!==null)count(load,1,1000000)
      // Keep the parallel pair as a fraction until the final division.
      const p=load===null?lower:lower*load,q=load===null?1:lower+load
      const resistance=p/q,volts=vin*p/(top*q+p)
      const path=load===null?'开路，没有负载支路。下臂为 '+lower+' Ω。':
        '下臂并联，'+lower+' × '+load+' / ('+lower+' + '+load+')'+result(resistance)+' Ω。'
      return {name,load,resistance,volts,readout:'输出'+result(volts)+' V',
        explanation:path+'按未舍入的下臂电阻 R 计算，'+vin+' × R / ('+top+' + R)'+result(volts)+' V。'}
    })
  }
  function lever({rows:a}) {
    rows(a,['leftN','leftCm','rightN','rightCm'])
    return a.map(r=>{
      const {leftN:l,leftCm:x,rightN:h,rightCm:y}=r
      for(const f of [l,h])count(f,1,1000)
      for(const d of [x,y])count(d,1,100)
      const net=l*x-h*y
      const motion=net===0?'力矩平衡':net>0?'左端下沉':'右端下沉'
      return {...r,net,readout:motion+'，合力矩 '+net+' N·cm',
        explanation:'左边 '+l+' × '+x+' = '+l*x+' N·cm，右边 '+h+' × '+y+' = '+h*y+' N·cm。逆时针为正，左减右得 '+net+' N·cm。'}
    })
  }
  function ip(s) {
    ensure(typeof s==='string'&&/^(?:0|[1-9]\d{0,2})(?:\.(?:0|[1-9]\d{0,2})){3}$/.test(s),'IPv4 地址格式不合法')
    return s.split('.').reduce((a,b)=>a*256+count(+b,0,255),0)
  }
  function router({ports,routes,rows:a}) {
    machine(ports)
    rows(a,['dest'])
    const entries=list(routes,1,16).map(route=>{
      const [prefix,out]=list(route,2,2)
      const pair=typeof prefix==='string'&&/^([0-9.]+)\/(0|[1-9]\d?)$/.exec(prefix)
      ensure(pair,'需要规范网络前缀')
      const base=ip(pair[1]),bits=count(+pair[2],0,32),span=2**(32-bits)
      ensure(base%span===0,'有主机位未清零')
      return {prefix,base,span,out:count(out,1,ports.length)}
    }).sort((a,b)=>a.span-b.span)
    unique(entries.map(r=>r.prefix))
    return a.map(({name,dest})=>{
      const target=ip(dest),matches=entries.filter(r=>r.base<=target&&target<r.base+r.span)
      const best=matches[0]
      return {name,dest,up:[],outputs:best?[best.out]:[],
        readout:best?best.prefix+' → '+best.out+' 口 · '+ports[best.out-1]:'没有匹配路由',
        explanation:'目的 '+dest+'。'+(best?'覆盖它的前缀从长到短为 '+matches.map(r=>r.prefix).join('、')+'。取第一条，送至 '+best.out+' 口。':'表中没有前缀覆盖这个地址，没有可选出口。')}
    })
  }
  function sampling({rate,rows:a}) {
    count(rate,2,100000)
    rows(a,['hz'])
    return a.map(({name,hz})=>{
      count(hz,0,rate*2)
      const r=hz%rate,folded=Math.min(r,rate-r)
      const samples=Array.from({length:13},(_,i)=>Number(Math.cos(2*Math.PI*folded*i/rate).toFixed(10)))
      return {name,hz,folded,samples,readout:hz+' Hz 的样本对应 '+folded+' Hz',
        explanation:'每秒采 '+rate+' 点。'+hz+' 除以 '+rate+' 余 '+r+'，取 '+r+' 和 '+(rate-r)+' 中较小者。'+
          (2*folded===rate?'恰在边界，样本交替为 1、−1。':folded===hz?'原频率在第一频区内。':'折叠后与低频余弦在采样时刻同值。')}
    })
  }
  function slope({x0,y0,rows:a}) {
    for(const p of [x0,y0])count(p,-100,100)
    rows(a,['x','y'])
    const diff=(s,e)=>e+' − ('+s+') = '+(e-s)
    return a.map(({name,x,y})=>{
      const dx=count(x,-100,100)-x0,dy=count(y,-100,100)-y0
      const slope=dx===0?null:dy===0?0:dy/dx
      return {name,x,y,dx,dy,slope,readout:dx?'斜率 '+dy+' / ('+dx+')'+result(slope):
          dy?'竖直线，斜率未定义':'两点重合，不能确定唯一直线',
        explanation:'横向差 '+diff(x0,x)+'，纵向差 '+diff(y0,y)+'。'+
          (dx?'纵向差除以横向差，次序都从 A 指向 B。':'横向差为零，不能作分母。')}
    })
  }
  return [
    ['divider',[['vin','top','lower','rows'],divider]],
    ['lever',[['rows'],lever]],
    ['router',[['ports','routes','rows'],router]],
    ['sampling',[['rate','rows'],sampling]],
    ['slope',[['x0','y0','rows'],slope]]
  ]
}
export function guide(s) {
  switch(s.kind){
    case 'divider':return '从上往下看，电源 '+s.vin+' V，上臂 '+s.top+' Ω，下臂 '+s.lower+' Ω。右支路并在下臂两端。圆点对地电压就是输出。'
    case 'lever':return '三角尖端是支点。看两支向下的力各离支点多远，再分别乘力。左右共用刻度，靠得太近时同时放大并标“局部”。箭头只标方向。1 N·cm 等于 0.01 N·m。'
    case 'router':return '左到右各口依次通往 '+s.ports.join('、')+'。只看下排长灯，亮起的是选中出口。路由表为 '+s.routes.map(([p,i])=>p+' → '+i+' 口').join('，')+'。'
    case 'sampling':return '上排是原波形，下排是折叠到低频区的余弦。横向一个刻度代表 1/'+s.rate+' 秒，圆点代表采样值。对齐同列的点，再比两点之间的曲线。'
    case 'slope':return '从 A ('+s.x0+', '+s.y0+') 出发，沿虚线先走横向差，再走纵向差到 B。右正左负，上正下负。实线表示两点确定的直线在图中的部分。'
  }
}
