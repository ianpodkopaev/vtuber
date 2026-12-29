"""A read-only comparison of the unmodified drawing and measured contours."""
import html
import json
import os
from urllib.parse import quote


def render(source,page,data):
    try:
        href=quote(os.path.relpath(source,page.parent).replace(os.sep,"/"))
    except ValueError:
        href=source.as_uri()
    body=json.dumps(data,ensure_ascii=False,allow_nan=False).replace("<",r"\u003c")
    return TEMPLATE.replace("@IMAGE",html.escape(href,quote=True)).replace("@DATA",body)


TEMPLATE="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HairLab · 发流与遮挡</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#292438;background:#f4f3f8;font:15px/1.6 'Microsoft YaHei UI',sans-serif}
main{display:grid;grid-template-columns:minmax(0,1fr) 340px;max-width:1500px;margin:auto;gap:16px;padding:16px}
section,aside{background:white;border-radius:18px}section{position:sticky;top:16px;align-self:start;overflow:hidden}
aside{padding:20px;max-height:calc(100vh - 32px);overflow:auto}svg{display:block;width:100%;height:calc(100vh - 32px)}
h1{font-size:23px;margin:0 0 12px}h2{font-size:16px;margin:20px 0 7px}p{color:#655d72;font-size:14px}
button{cursor:pointer;color:inherit;font:inherit;border:1px solid #e3deec;background:white;border-radius:8px;padding:5px 9px;margin:2px}
button.on,button:hover{background:#392e53;color:white}button.pair{display:block;text-align:left;width:100%;margin:6px 0}
label{display:inline-block;margin-right:6px;cursor:pointer}input{accent-color:#6a4e91}
#detail{padding:10px 12px;background:#f4f3f8;border-radius:9px;line-height:1.65;font-size:14px}
#bands button{font:14px/1.4 Consolas,monospace}
#rows{font-variant-numeric:tabular-nums}small{display:block;opacity:.73}a{color:#624c82}
@media(max-width:800px){main{display:block;padding:6px}svg{height:53vh}section{top:0}aside{max-height:none;margin-top:6px}}
</style>
<main><section><svg id="scene" xmlns="http://www.w3.org/2000/svg">
<image id="ref" href="@IMAGE"/><path id="ink" stroke="#322e40" fill="none" stroke-width="1.4" stroke-linecap="round"/><g id="lines"></g><g id="cross"></g></svg></section>
<aside><h1>发流与遮挡</h1>
<div id="tabs"></div>
<p>箭头沿发束指向发梢。虚线表示证据较弱。点编号可单独查看。</p>
<div id="extras">
<label id="switch"><input id="outline" type="checkbox">线稿底图</label>
<label><input id="before" type="checkbox">旧路径</label>
<label><input id="hints" type="checkbox">引导点</label>
</div>
<label><input id="marks" type="checkbox" checked>显示走向</label>
<label><input id="zoom" type="checkbox" checked>放大交点</label>
<h2 id="title"></h2><div id="bands"></div>
<p id="detail"></p>
<h2>局部遮挡</h2><div id="rows"></div>
<p>选中交点时，绿色在外，橙色在内。灰色交点保留未知。数字表示交点附近的线条响应与两侧的比值。成对边界取各交点比值的中位数。</p>
<a href="@IMAGE" target="_blank">打开原画 ↗</a></aside></main>
<script>
const data=@DATA, $=id=>document.getElementById(id);
const [w,h]=data.size, svg=$("scene");
$("ref").setAttribute("width",w);$("ref").setAttribute("height",h);
const palette=["#9dfdf2","#ffe9a0","#bde3ff","#ffb386","#ffafc8"];
const groups=Object.keys(data.bundles);
const corrected=Object.keys(data.tracks).filter(k=>data.tracks[k].ribbon);
$("ink").setAttribute("d",data._outline||"");
$("switch").hidden=!data._outline;
$("extras").hidden=!corrected.length&&!data._outline;
if(!corrected.length)for(const k of ["before","hints"])$(k).parentElement.style.display="none";
let mode=corrected.length?"修正处":groups.length?"主发组":"全图",active=-1,focusKey="";
const buttons=["主发组","全图","原画"];
if(!groups.length)buttons.shift();
if(corrected.length)buttons.unshift("修正处");
buttons.forEach(label=>{let b=document.createElement("button");b.textContent=label;
 b.onclick=()=>{mode=label;active=-1;focusKey="";$("marks").checked=mode!=="原画";if(mode==="原画")$("outline").checked=false;draw()};$("tabs").append(b)});
$("title").textContent="逐束看走向";
function select(key){
 focusKey=key===focusKey?"":key;active=-1;$("marks").checked=true;
 if(mode==="原画")mode=groups.length?"主发组":"全图";draw()
}
const labels={sweep:"主弧线",crossing:"有交点支持的局部边线",detail:"短分叉",short:"范围不足",weak:"可见段不足",duplicate:"重复边线"};
function report(key,hit){
 if(hit?.contacts)return (hit.over?hit.over+" 从外侧经过。":"未确认遮挡。")+"边界交点共 "+hit.contacts.length+" 处，其中 "+hit.contacts.filter(c=>c.vote).length+" 处有方向证据。";
 if(hit)return (hit.over?"两侧可见度和局部方向都支持这一顺序。":"局部线索不足，未用于约束遮挡。")+" 交点 ("+hit.xy.join(", ")+")";
 if(!key&&mode==="修正处")return "按标注确定发束走向，再沿原画找两侧边界。浅色带表示估计宽度。勾选旧路径可对照纠正前的接线。";
 if(!key)return Object.keys(data.tracks).length+" 条候选边线，"+groups.length+" 组用于造型。"+
  (data.selection?"按发尾高度估计内外层。交点上的遮挡单独判读。":"");
 const l=data.tracks[key],p=l.sweep_px;
 const desc=p.slice(1).map(([x,y],i)=>{
   let diff=x-p[i][0],down=y>=p[i][1]?"下":"上";
   return Math.abs(diff)<.028*(data.hem_y-data.crown_y)?"向"+down:(diff>0?"右":"左")+down
 });
 const state=data.bundles[key],role=state?(state.kind==="under"?"内层":"外层"):"未采用";
 if(l.ribbon){
  const travel=[],pts=l.points,step=Math.max(2,Math.floor(pts.length/6));
  for(let i=0;i<pts.length-1;i+=step){
   const [u,v]=pts[Math.min(i+step,pts.length-1)],dx=u-pts[i][0],dy=v-pts[i][1];
   const name=["向右","右下","向下","左下","向左","左上","向上","右上"][(Math.round(Math.atan2(dy,dx)*4/Math.PI)+8)%8];
   if(travel[travel.length-1]!==name&&Math.hypot(dx,dy)>7)travel.push(name);
  }
  return key+" · "+role+" · "+travel.join(" → ")+"。双边都有线条支持的采样点占 "+Math.round(l.ribbon.paired_fraction*100)+"%。"+(l.ribbon.parent?"沿 "+l.ribbon.parent+" 分出。":"");
 }
 return key+" · "+role+" · "+desc.join(" → ")+"。"+(labels[l.selection]||"指定边线")+"，可见段占 "+Math.round(l.coverage*100)+"%。"+
   (p.length>2?"转弯位置 "+p.slice(1,-1).map(q=>"("+q.join(", ")+")").join("、"):"")
}
const rows=data.crossings.slice().sort((a,b)=>Number(!!b.over)-Number(!!a.over));
for(const [i,r] of rows.entries()){
 let b=document.createElement("button");b.className="pair";
 b.textContent=(i+1)+"  "+(r.over?r.over+" 盖住 "+r.under:r.pair.join(" × ")+"  未判定");
 let m=document.createElement("small");m.textContent=r.pair.map((k,j)=>k+" "+r.continuity[j].toFixed(2)).join("  /  ");
 b.append(m);b.onclick=()=>{active=active===i?-1:i;focusKey="";$("marks").checked=true;draw()};$("rows").append(b)
}
function node(parent,tag,attrs,txt=""){
 let o=document.createElementNS(svg.namespaceURI,tag);for(let k in attrs)o.setAttribute(k,attrs[k]);o.textContent=txt;$(parent).append(o);return o
}
function draw(){
 $("lines").replaceChildren();$("cross").replaceChildren();
 const ink=$("outline").checked&&data._outline;
 $("ref").style.display=ink?"none":"block";$("ink").style.display=ink?"block":"none";
 const hit=rows[active],zoom=!!hit&&$("zoom").checked;
 const R=.145*h;
 let box=zoom?[hit.xy[0]-R,hit.xy[1]-R,2*R,2*R]:[0,0,w,h];
 if(!hit&&(mode==="修正处"||focusKey)&&$("zoom").checked){
  const pts=(focusKey?[focusKey]:corrected).flatMap(k=>data.tracks[k].points);
  const xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]),pad=h*.085;
  box=[Math.min(...xs)-pad,Math.min(...ys)-pad,Math.max(...xs)-Math.min(...xs)+2*pad,Math.max(...ys)-Math.min(...ys)+2*pad]
 }
 const scale=Math.max(.39,Math.max(box[2],box[3])/1254);
 svg.setAttribute("viewBox",box.join(" "));
 Array.from($("tabs").children).forEach(b=>b.classList.toggle("on",!hit&&!focusKey&&b.textContent===mode));
 Array.from($("rows").children).forEach((b,i)=>b.classList.toggle("on",i===active));
 const shown=mode==="修正处"?corrected:mode==="全图"||!groups.length?Object.keys(data.tracks):groups;
 $("bands").replaceChildren();
 for(const k of shown){
  let b=document.createElement("button");b.textContent=k;b.onclick=()=>select(k);
  b.classList.toggle("on",k===focusKey||!!hit&&hit.pair.includes(k));$("bands").append(b)
 }
 $("detail").textContent=report(focusKey,hit);
 if(!$("marks").checked)return;
 const ids=hit?hit.pair:focusKey?[focusKey]:shown;
 ids.forEach((key,i)=>{
  const l=data.tracks[key],p=l.points;
  const colors=ink?["#057968","#a34608","#1561b2","#98358c","#943438"]:palette;
  const c=hit?.over?(key===hit.over?(ink?"#007861":"#58fac0"):(ink?"#bd4808":"#ff9954")):colors[(l.ribbon?corrected.indexOf(key):i)%colors.length];
  if(l.ribbon){
   const r=l.ribbon,pts=points=>points.map(x=>x.join(",")).join(" ");
   node("lines","polygon",{points:pts([...r.sides.map(q=>q[0]),...r.sides.map(q=>q[1]).reverse()]),fill:c,opacity:.16});
   for(const side of [0,1])for(let j=1;j<p.length;j++){
     const [x1,y1]=r.sides[j-1][side],[x2,y2]=r.sides[j][side];
     if(r.edge_visible[j][side])node("lines","line",{x1,y1,x2,y2,stroke:c,"stroke-width":scale*1.3,opacity:.85});
   }
   if($("before").checked)node("lines","polyline",{points:pts(r.previous),stroke:"#ef4c63",fill:"none","stroke-width":3.3*scale,"stroke-dasharray":7*scale+" "+3*scale});
   if($("hints").checked)r.via_px.forEach(([x,y])=>node("lines","circle",{cx:x,cy:y,r:4.8*scale,fill:"#fa4952",stroke:"white","stroke-width":scale}));
  }
  for(let j=1;j<p.length;j++){
   node("lines","line",{x1:p[j-1][0],y1:p[j-1][1],x2:p[j][0],y2:p[j][1],stroke:c,"stroke-width":scale*3,
    "stroke-dasharray":l.visible[j]?"none":(scale*4)+" "+(scale*4),opacity:l.visible[j] ? .92 : .62});
   if(j%10===5){const [x,y]=p[j],t=Math.atan2(y-p[j-1][1],x-p[j-1][0])*180/Math.PI;
    node("lines","path",{d:"M-9 -6 L5 0 L-9 6Z",transform:"translate("+x+" "+y+") rotate("+t+") scale("+scale+")",fill:c})}
  }
  const [x,y]=p[Math.floor(p.length*.28)];
  if(!zoom){const label=node("lines","text",{x,y,fill:c,stroke:ink?"white":"#221b32","paint-order":"stroke","stroke-width":4*scale,"font-size":17*scale,"text-anchor":"middle"},key);
   label.style.cursor="pointer";label.onclick=()=>select(key)}
  if(focusKey)l.sweep_px.slice(1,-1).forEach(([x,y])=>node("cross","circle",{cx:x,cy:y,r:8*scale,fill:c,stroke:"white","stroke-width":2*scale}));
 });
 rows.forEach((r,i)=>{
  if(hit&&i!==active||!r.pair.every(k=>ids.includes(k)))return;
  const [x,y]=r.xy;
  if(!zoom){let m=node("cross","circle",{cx:x,cy:y,r:13*scale,fill:r.over?"#057661":"#686079",stroke:"white","stroke-width":1.4*scale});
   m.style.cursor="pointer";m.onclick=()=>$("rows").children[i].click();
   node("cross","text",{x,y:y+5*scale,fill:"white","text-anchor":"middle","font-size":15*scale,"pointer-events":"none"},i+1)}
  else if(r.contacts?.length)r.contacts.forEach(o=>node("cross","circle",{cx:o.xy[0],cy:o.xy[1],r:6*scale,fill:o.vote?"#078167":"#787586",stroke:"white","stroke-width":scale*1.4}))
  else node("cross","circle",{cx:x,cy:y,r:16*scale*3,fill:"none",stroke:ink?"#5d406c":"white","stroke-width":2*scale})
 })
}
for(const k of ["zoom","marks","before","hints","outline"])$(k).onchange=draw;draw()
</script></html>"""
