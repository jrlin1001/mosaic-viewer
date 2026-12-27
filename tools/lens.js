// Minerva stores Group and Rad. Mosaic adds viewport-relative position and opacity.
let lens=null,previousLens=null;
const lensPlane=document.createElement('canvas');

function lensSettings(value){
 if(!value||!groups.some(g=>g.name===value.Group)||value.Group===groups[group].name)return null;
 const [x,y]=Array.isArray(value.MosaicCenter)?value.MosaicCenter:[];
 const radius=Number(value.Rad);
 return {Group:value.Group,Rad:Number.isFinite(radius)&&radius>0?clamp(Math.round(radius),60,600):150,
  MosaicOpacity:Number.isFinite(value.MosaicOpacity)?clamp(value.MosaicOpacity,0,1):1,
  MosaicCenter:[x,y].map(v=>Number.isFinite(v)?clamp(v,0,1):.5)};
}

function lensUI(){
 $('lens').disabled=groups.length<2;
 $('lens').title=groups.length<2?'Save a second channel group to compare views.':'Toggle comparison lens (L)';
 $('lens').setAttribute('aria-pressed',String(!!lens));
 $('lens').classList.toggle('on',!!lens);
 $('lensControls').hidden=!lens;
 if(!lens){lensPlane.width=1;return}
 $('lensGroup').replaceChildren(...groups.filter(g=>g!==groups[group]).map(g=>new Option(g.name,g.name)));
 $('lensGroup').value=lens.Group;
 lensValues();
}
function lensValues(){
 $('lensRadius').value=lens.Rad;
 $('lensOpacity').value=Math.round(lens.MosaicOpacity*100);
 put('radiusValue',lens.Rad+' px');put('opacityValue',$('lensOpacity').value+'%');
}
function loadLens(value){
 lens=lensSettings(value);previousLens=null;lensUI();
}
$('lens').onclick=()=>{
 pausePlayback();
 if(lens){previousLens=lens;lens=null}
 else{
  const other=otherGroup(comparison?.Group);
  if(comparison){
   loadComparison(null);
   if(fitMode)fit();else constrain();
   lens=lensSettings({Group:other.name});
  }else lens=lensSettings(previousLens)||lensSettings({Group:other.name});
 }
 lensUI();redraw();
};
$('lensGroup').onchange=e=>{pausePlayback();lens.Group=e.target.value;redraw()};
$('lensRadius').oninput=e=>{pausePlayback();lens.Rad=e.target.valueAsNumber;lensValues();redraw()};
$('lensOpacity').oninput=e=>{pausePlayback();lens.MosaicOpacity=e.target.valueAsNumber/100;lensValues();redraw()};
$('centerLens').onclick=()=>{pausePlayback();lens.MosaicCenter=[.5,.5];redraw()};

function lensCircle(){
 const [x,y]=lens.MosaicCenter;
 return {x:x*W,y:y*H,r:Math.min(lens.Rad,Math.min(W,H)*.46)};
}
function lensHit(e){
 if(!lens||tool!=='pan')return null;
 const {x,y,r}=lensCircle(),d=Math.hypot(e.offsetX-x,e.offsetY-y);
 return Math.abs(d-r)<=10?'resize':d<r?'move':null;
}
function beginLensDrag(e){
 const mode=lensHit(e);
 if(!mode)return false;
 const {x,y,r}=lensCircle();
 drag={id:e.pointerId,lens:mode,x:e.offsetX-x,y:e.offsetY-y,r};
 canvas.style.cursor=mode==='move'?'grabbing':'nwse-resize';
 return true;
}
function moveLens(e){
 if(drag.lens==='move'){
  lens.MosaicCenter=[clamp((e.offsetX-drag.x)/W,0,1),clamp((e.offsetY-drag.y)/H,0,1)];
 }else{
  const {x,y}=lensCircle();
  const delta=Math.hypot(e.offsetX-x,e.offsetY-y)-Math.hypot(drag.x,drag.y);
  lens.Rad=clamp(Math.round(drag.r+delta),60,600);
  lensValues();
 }
 redraw();
}

// The inverse-rotated circle has the same radius. Composite only its bounding
// square, using the base image's tile grid, rounding, scale and color pipeline.
function paintLens(ratio,composite){
 const {x,y,r}=lensCircle();
 const [u,v]=unrotate(x-W/2,y-H/2);
 const left=Math.floor((W/2+u-r)*ratio)-1,top=Math.floor((H/2+v-r)*ratio)-1;
 const side=Math.ceil(2*r*ratio)+3;
 if(lensPlane.width!==side||lensPlane.height!==side)lensPlane.width=lensPlane.height=side;
 const layer=lensPlane.getContext('2d');
 layer.setTransform(1,0,0,1,-left,-top);
 layer.clearRect(left,top,side,side);
 const before=waiting+missing;
 const other=groups.find(g=>g.name===lens.Group);
 composite(layer,defaultLayers(other),cx+u/scale,cy+v/scale,2*r,2*r);
 const ready=waiting+missing===before;
 ctx.save();
 ctx.setTransform(ratio,0,0,ratio,0,0);
 ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);
 if(ready){
  ctx.save();ctx.clip();ctx.globalAlpha=lens.MosaicOpacity;
  if(transformed())rotateView(1);
  ctx.drawImage(lensPlane,left/ratio,top/ratio,side/ratio,side/ratio);
  ctx.restore();
 }
 ctx.lineWidth=4;ctx.strokeStyle='#10111bcc';ctx.stroke();
 ctx.lineWidth=2;ctx.strokeStyle='#6be6d0';ctx.stroke();
 const label=ready?lens.Group+(lens.MosaicOpacity<1?' · '+Math.round(lens.MosaicOpacity*100)+'%':''):
  (missing?'Lens unavailable':'Loading lens…');
 ctx.font='600 13px Arial, sans-serif';ctx.textBaseline='middle';
 const w=Math.min(W-4,220,ctx.measureText(label).width+20);
 const tx=clamp(x-w/2,2,W-w-2),ty=y-r>28?y-r-27:Math.min(H-26,y+r+4);
 ctx.fillStyle='#10111bea';ctx.fillRect(tx,ty,w,23);
 ctx.fillStyle='#98efde';ctx.fillText(label,tx+10,ty+12,Math.max(1,w-20));
 ctx.restore();
}
