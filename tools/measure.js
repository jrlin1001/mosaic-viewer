// Like area ROIs, paths are stored in untransformed image-height units.
// One vertex is a point. Open paths never inherit polygon closure or fill.
const pathTypes=['point','line','polyline'];
const isPath=m=>pathTypes.includes(m.type);
const isROI=m=>isArea(m)||isPath(m);
const markerNames=['dot','ring','cross','star'];
let countContinuously=true,numberPoints=false,showLengths=true;
const pen={marker:'ring',size:6,weight:2,opacity:100,dashed:false,head:false,label:true};
function pathStyle(s={}){
 const within=(v,low,high,fallback)=>Number.isFinite(v)?clamp(v,low,high):fallback;
 return {marker:markerNames.includes(s.marker)?s.marker:'ring',size:within(s.size,2,30,6),
  weight:within(s.weight,.1,100,2),opacity:within(s.opacity,0,100,100),dashed:s.dashed===true,
  head:s.head===true,label:s.label!==false,ink:isColor(s.ink)?s.ink:undefined};
}
function pathFields(m){
 return {type:m.type,points:clone(m.points),...(m.omero?{omero:clone(m.omero)}:{}),name:String(m.name||'').slice(0,512),note:String(m.note||'').slice(0,2048),
  category:categories.has(m.category)?m.category:uncategorized,...annotationTags(m.layer,m.author),...pathStyle(m),
  number:m.type==='point'&&Number.isSafeInteger(m.number)&&m.number>0?m.number:undefined};
}
function validPath(type,points){
 return Array.isArray(points)&&points.every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite))&&
  (type==='point'?points.length===1:(type==='line'?points.length===2:type==='polyline'&&points.length>=2)
   &&points.some(([x,y])=>x!==points[0][0]||y!==points[0][1]));
}
function pathDistance(points){
 let d=0;
 for(let i=1;i<points.length;i++){
  const [x,y]=points[i-1],[u,v]=points[i];d+=Math.hypot(u-x,v-y)
 }
 return d*height;
}
function lengthText(px){
 const ppm=Number(ex.PixelsPerMicron);
 if(!(ppm>0&&Number.isFinite(ppm)))return +px.toFixed(2)+' px';
 const um=px/ppm;
 return um>=1000?+(um/1000).toFixed(3)+' mm':+um.toPrecision(4)+' µm';
}
function drawPath(m){
 const pts=m.points,first=pts[0],X=p=>sx(p[0]*height),Y=p=>sy(p[1]*height);
 let x=X(first),y=Y(first);
 const dot=m.type==='point',color=m.ink||markColor(m);
 ctx.save();ctx.globalAlpha=m.opacity/100;ctx.lineCap=ctx.lineJoin='round';
 ctx.lineWidth=m.weight;ctx.strokeStyle=ctx.fillStyle=color;ctx.shadowColor='#000';ctx.shadowBlur=3;
 let label=m.omero?m.omero.label||'':m.name||'';
 if(dot){
  const r=m.size;
  ctx.beginPath();
  if(m.marker==='cross'){
   ctx.moveTo(x-r,y);ctx.lineTo(x+r,y);ctx.moveTo(x,y-r);ctx.lineTo(x,y+r)
  }else if(m.marker==='star'){
   for(let i=0;i<10;i++){
    const a=i*Math.PI/5-Math.PI/2,s=i%2?r*.43:r;
    ctx.lineTo(x+s*Math.cos(a),y+s*Math.sin(a))
   }
   ctx.closePath()
  }else ctx.arc(x,y,r,0,2*Math.PI);
  if(m.marker==='dot'&&m.omero){
   if(isColor(m.omero.fill)&&!m.ink){
    ctx.globalAlpha=m.omero.opacity??1;ctx.fillStyle=m.omero.fill;ctx.fill();ctx.globalAlpha=m.opacity/100;ctx.fillStyle=color
   }else ctx.fill();
   ctx.stroke()
  }else if(m.marker==='dot'||m.marker==='star')ctx.fill();else ctx.stroke();
  if(m.number)label=[m.number,label].filter(Boolean).join(' ')
 }else{
  if(m.dashed)ctx.setLineDash([8,5]);
  ctx.beginPath();ctx.moveTo(x,y);
  for(const p of pts.slice(1))ctx.lineTo(X(p),Y(p));
  ctx.stroke();ctx.setLineDash([]);
  const last=pts.at(-1),prev=pts.findLast(p=>X(p)!==X(last)||Y(p)!==Y(last));
  function arrowhead(tip,base){
   const u=X(tip),v=Y(tip),a=Math.atan2(v-Y(base),u-X(base)),r=10+m.weight;
   ctx.beginPath();ctx.moveTo(u,v);
   for(const b of [a-.4,a+.4])ctx.lineTo(u-r*Math.cos(b),v-r*Math.sin(b));
   ctx.fill()
  }
  if(m.head&&prev)arrowhead(last,prev);
  if(m.omero?.start){
   const next=pts.find(p=>X(p)!==X(first)||Y(p)!==Y(first));
   if(next)arrowhead(first,next)
  }
  const i=Math.floor(pts.length/2);
  if(!i){ctx.restore();return}
  x=(X(pts[i-1])+X(pts[i]))/2;y=(Y(pts[i-1])+Y(pts[i]))/2;
  if(showLengths&&m.label)label=[label,lengthText(pathDistance(pts))].filter(Boolean).join(' · ');
  if(m===draft||tool==='moveMark')for(const p of pts){
   ctx.beginPath();ctx.arc(X(p),Y(p),4,0,2*Math.PI);ctx.fill()
  }
 }
 if(label){
  ctx.translate(x,y);upright();ctx.font='600 13px Arial';ctx.lineWidth=3;ctx.strokeStyle='#090910';
  const dx=dot?m.size+4:0,dy=dot?4:-7;
  ctx.strokeText(label,dx,dy);ctx.fillText(label,dx,dy)
 }
 ctx.restore()
}
function updateCounter(){
 const on=tool==='point';
 $('countStatus').hidden=!on;
 if(!on)return;
 const n=marks.filter(m=>m.type==='point'&&m.category===activeCategory&&layerLabel(m)===activeLayer).length;
 put('countStatus',activeLayer+' · '+activeCategory+' · '+n);
}
function pointSummary(el){
 const counts=new Map();let total=0;
 for(const m of marks){
  if(m.type!=='point')continue;
  const key=JSON.stringify([layerLabel(m),m.category]);
  counts.set(key,(counts.get(key)||0)+1);total++
 }
 el.replaceChildren();el.hidden=!total;
 if(!total)return;
 const heading=document.createElement('summary');
 heading.textContent=total+' points by layer and category (including hidden)';
 el.append(heading);
 const rows=['layer,category,points'];
 for(const [key,n] of counts){
  const [layer,category]=JSON.parse(key),row=document.createElement('div');
  row.textContent=layer+' · '+category+' — '+n;el.append(row);
  rows.push([csvField(layer),csvField(category),n].join(','))
 }
 const button=document.createElement('button');button.textContent='Export counts CSV';
 button.onclick=()=>saveFile(new Blob([rows.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}),stem()+'-counts.csv');
 el.append(button)
}
function penDialog(m){
 const s=m||pen,point=!m||m.type==='point',line=!m||m.type!=='point';
 modal(m?'Edit '+shapeName(m).toLowerCase():'Drawing options',
  '<div id="penForm">'+(m?'<label>Name<input id="pathName" type="text" maxlength="512"></label><label>Notes<textarea id="pathNote" maxlength="2048" rows="2"></textarea></label>':'')+
  (point?'<div class="row"><label class="grow">Marker<select id="markerShape"><option value="ring">Open circle</option><option value="dot">Dot</option><option value="cross">Crosshair</option><option value="star">Star</option></select></label><label>Radius (px)<input id="markerSize" type="number" min="2" max="30" required></label></div>':'')+
  (!m?'<label><input type="checkbox" id="continuous"> Keep adding points until Esc</label><label><input type="checkbox" id="autoNumber"> Number new points within this waypoint</label>':'')+
  '<div class="row"><label>Width (px)<input type="number" id="pathWidth" min="0.1" max="100" step="any" required></label><label>Opacity (%)<input type="number" id="pathAlpha" min="0" max="100" step="any" required></label></div>'+
  '<div class="row"><label><input type="checkbox" id="customInk"> Custom color instead of category</label><input type="color" aria-label="Custom color" id="pathInk"></div>'+
  (line?'<div class="row"><label><input type="checkbox" id="pathDash"> Dashed</label><label><input type="checkbox" id="pathHead"> Arrowhead</label><label><input type="checkbox" id="pathLabel"> Show length</label></div>':'')+
  '<button class="primary" id="penOK">Apply</button></div>');
 if(m){$('pathName').value=m.name||'';$('pathNote').value=m.note||''}
 else{$('continuous').checked=countContinuously;$('autoNumber').checked=numberPoints}
 if(point){$('markerShape').value=s.marker;$('markerSize').value=s.size}
 if(line){$('pathDash').checked=s.dashed;$('pathHead').checked=s.head;$('pathLabel').checked=s.label}
 $('pathWidth').value=s.weight;$('pathAlpha').value=s.opacity;
 $('customInk').checked=!!s.ink;$('pathInk').value=s.ink||categories.get(s.category||activeCategory);
 $('pathInk').oninput=()=>$('customInk').checked=true;
 $('penOK').onclick=()=>{
  if(!$$('#penForm input').every(input=>input.reportValidity()))return;
  if(point){s.marker=$('markerShape').value;s.size=$('markerSize').valueAsNumber}
  if(line){s.dashed=$('pathDash').checked;s.head=$('pathHead').checked;s.label=$('pathLabel').checked}
  s.weight=$('pathWidth').valueAsNumber;s.opacity=$('pathAlpha').valueAsNumber;
  s.ink=$('customInk').checked?$('pathInk').value:undefined;
  if(m){m.name=$('pathName').value;m.note=$('pathNote').value;changed=true;redraw();roiPanel()}
  else{countContinuously=$('continuous').checked;numberPoints=$('autoNumber').checked;$('dlg').close()}
 }
}
$('penOptions').onclick=()=>penDialog(null);

const vertex=(x,y)=>[clamp(x,0,width)/height,clamp(y,0,height)/height];
function addPath(){
 const mark=draft;
 if(!mark||!validPath(mark.type,mark.points))return;
 if(mark.type==='point'&&numberPoints)
  mark.number=marks.reduce((n,m)=>Math.max(n,m.number||0),0)+1;
 tagNewMark(mark);marks.push(mark);changed=true;storyUI();
 setTool(mark.type==='point'&&countContinuously?'point':'pan')
}
function finishPath(){
 if(tool!=='polyline'||!draft)return;
 if(draft.points.length<2){say('Choose at least two distinct points.');return}
 addPath()
}
function startPath(x,y){
 const p=vertex(x,y);
 if(tool==='polyline'&&draft){
  const [u,v]=draft.points.at(-1);
  if(Math.hypot(p[0]-u,p[1]-v)*scale*height>=2)draft.points.push(p);
 }else draft={...pen,type:tool,category:activeCategory,points:tool==='line'?[p,p]:[p]};
 redraw()
}
function endPath(e){
 const p=vertex(...point(e));
 if(tool==='polyline'){drag=null;return}
 if(tool==='line'){
  draft.points[1]=p;
  if(pathDistance(draft.points)*scale<2){setTool('pan');return}
 }
 addPath()
}

// Move from a snapshot so cancelled edits never alter saved geometry.
function pickMark(x,y){
 if(!showMarks)return;
 const d=10/(scale*height);
 let areaHit;
 for(let i=marks.length-1;i>=0;i--){
  const m=marks[i];
  if(!visibleMark(m))continue;
  const pts=m.points||[[m.x,m.y],[m.u,m.v]];
  if(isPath(m)||m.type==='arrow'){
   const j=pts.findIndex(([a,b])=>Math.hypot(a-x,b-y)<=d);
   if(j>=0)return {i,j,original:m}
  }
  if(isArea(m)){
   const b=areaBounds(m);
   if(x>=b.x-d&&x<=b.u+d&&y>=b.y-d&&y<=b.v+d)return {i,j:-1,original:m}
  }else for(let j=1;j<pts.length;j++){
   const [a,b]=pts[j-1],dx=pts[j][0]-a,dy=pts[j][1]-b;
   const t=clamp(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy||1),0,1);
   if(Math.hypot(x-a-t*dx,y-b-t*dy)<=d)return {i,j:-1,original:m}
  }
 }
 return areaHit
}
function movePicked(x,y){
 const {original:m,j}=drag.pick;
 draft=clone(m);
 const p=vertex(x,y);
 if(j>=0){
  if(m.omero?.kind==='label'){
   draft.omero.vertices=[p];[draft.x,draft.y]=p;[draft.u,draft.v]=p
  }else if(m.points)draft.points[j]=p;
  else if(j===0)[draft.x,draft.y]=p;
  else [draft.u,draft.v]=p;
 }else{
  const b=areaBounds(m);
  const dx=clamp(p[0]-drag.a,-b.x,width/height-b.u),dy=clamp(p[1]-drag.b,-b.y,1-b.v);
  const shifted=ring=>ring.map(([x,y])=>[x+dx,y+dy]);
  if(m.points){draft.points=shifted(m.points);if(m.holes)draft.holes=m.holes.map(shifted)}
  else{draft.x+=dx;draft.y+=dy;draft.u+=dx;draft.v+=dy}
 }
 redraw()
}
