// The overview is north-up in source image coordinates. Both comparison panes
// use this same camera, so the footprint is for a single pane.
const mini=$('miniMap'),mapImage=$('mapImage'),mapField=$('mapField');
let mapSignature='',mapDrag=null;
function mapCorners(){
 const u=paneWidth()/2,v=H/2;
 return [[-u,-v],[u,-v],[u,v],[-u,v]].map(([x,y])=>{
  const [dx,dy]=unrotate(x,y);
  return [(cx+dx/scale)/width,(cy+dy/scale)/height]
 })
}
function paintMap(){
 if(mini.hidden||!im)return;
 const max=Math.min(186,W*.35,H*.34),k=max/Math.max(width,height);
 const w=Math.max(1,Math.round(width*k*2)),h=Math.max(1,Math.round(height*k*2));
 const unit=2**maxLevel,dx=tw*unit,dy=th*unit;
 const nx=Math.ceil(width/dx),ny=Math.ceil(height/dy);
 if(nx*ny>64){
  put('mapCaption','Overview unavailable');mapImage.hidden=mapField.hidden=true;return
 }
 mapImage.hidden=mapField.hidden=false;
 const sources=[];
 for(const [i,l] of layers.entries()){
  if(!l.on||!l.gain)continue;
  const c=channels[i];
  for(let y=0;y<ny;y++)for(let x=0;x<nx;x++){
   sources.push({r:tile(path(c.p,maxLevel+'_'+x+'_'+y)),l,c,x,y})
  }
 }
 const sig=JSON.stringify([seq,w,h,layers,sources.map(s=>s.r.state)]);
 if(mapSignature!==sig){
  mapSignature=sig;
  mapImage.style.width=(w/2)+'px';mapImage.style.height=(h/2)+'px';
  mapImage.width=mapField.width=w;mapImage.height=mapField.height=h;
  const base=mapImage.getContext('2d'),plane=document.createElement('canvas'),b=plane.getContext('2d');
  base.fillStyle='#060609';base.fillRect(0,0,w,h);base.globalCompositeOperation='lighter';
  for(const {r,l,c,x,y} of sources){
   if(r.state!==1)continue;
   const x0=Math.round(x*dx/width*w),y0=Math.round(y*dy/height*h);
   const px=plane.width=Math.min(w,Math.round((x+1)*dx/width*w))-x0;
   const py=plane.height=Math.min(h,Math.round((y+1)*dy/height*h))-y0;
   if(!px||!py)continue;
   b.drawImage(r.img,0,0,Math.min(r.img.naturalWidth,Math.ceil(width/unit)-x*tw),
    Math.min(r.img.naturalHeight,Math.ceil(height/unit)-y*th),0,0,px,py);
   if(!c.rgb){b.globalCompositeOperation='multiply';b.fillStyle=l.color;b.fillRect(0,0,px,py)}
   for(let a=l.gain/100;a>0;a-=1){base.globalAlpha=Math.min(a,1);base.drawImage(plane,x0,y0)}
  }
 }
 put('mapCaption',!sources.length?'Channels off':sources.some(s=>!s.r.state)?'Loading…':
  sources.some(s=>s.r.state<0)?'Partial overview':comparison?'Left channels':'Overview');
 const g=mapField.getContext('2d');
 g.clearRect(0,0,w,h);g.beginPath();
 mapCorners().forEach(([x,y],i)=>i?g.lineTo(x*w,y*h):g.moveTo(x*w,y*h));
 g.closePath();g.fillStyle='#78e7d51a';g.fill();
 g.strokeStyle='#141323';g.lineWidth=6;g.stroke();
 g.strokeStyle='#96fff1';g.lineWidth=3;g.stroke();
 g.fillStyle='#fff';g.beginPath();g.arc(cx/width*w,cy/height*h,3,0,2*Math.PI);g.fill()
}
function mapPoint(e){
 const r=mapField.getBoundingClientRect();
 return [(e.clientX-r.left)/r.width*width,(e.clientY-r.top)/r.height*height]
}
function panMap(e){
 const [x,y]=mapPoint(e);fitMode=false;cx=x+mapDrag.x;cy=y+mapDrag.y;constrain()
}
mapField.onpointerdown=e=>{
 if(e.button||mapDrag||drag)return;
 pausePlayback();e.preventDefault();mapField.focus({preventScroll:true});mapField.setPointerCapture(e.pointerId);
 const [x,y]=mapPoint(e);
 // A click recenters. Starting near the center handle drags without a jump.
 const handle=Math.hypot((x-cx)/width*mapField.clientWidth,(y-cy)/height*mapField.clientHeight)<6;
 mapDrag={id:e.pointerId,x:handle?cx-x:0,y:handle?cy-y:0};panMap(e)
};
mapField.onpointermove=e=>{if(mapDrag?.id===e.pointerId)panMap(e)};
mapField.onpointerup=mapField.onlostpointercapture=mapField.onpointercancel=e=>{if(mapDrag?.id===e.pointerId)mapDrag=null};
mapField.onwheel=e=>{e.preventDefault();pausePlayback();zoom(Math.exp(-clamp(e.deltaY,-200,200)*.003),paneWidth()/2,H/2)};
mapField.onkeydown=e=>{
 const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
 if(!d)return;
 e.stopPropagation();e.preventDefault();pausePlayback();fitMode=false;cx+=d[0]*width/20;cy+=d[1]*height/20;constrain()
};
$('mapToggle').onclick=()=>{
 mini.hidden=!mini.hidden;
 $('mapToggle').setAttribute('aria-pressed',!mini.hidden);
 $('mapToggle').classList.toggle('on',!mini.hidden);
 mapSignature='';redraw()
};
$('mapClose').onclick=()=>$('mapToggle').click();
