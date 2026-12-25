// Layout changes reuse the existing mixer, so an unsaved mix is never reset.
const dock=$('channelDock'),mixer=$('dockMixer'),grip=$('dockGrip');
let dockPosition=null,dockDrag=null;
function focused(){return !dock.hidden}
function dockSettings(open){
 mixer.hidden=!open;
 $('dockAdjust').setAttribute('aria-expanded',open);
 $('dockAdjust').classList.toggle('on',open);
 if(open){toggleRotation(false);positionDock()}
}
function foldDock(fold){
 dock.classList.toggle('folded',fold);
 const button=$('dockFold');
 button.setAttribute('aria-expanded',!fold);
 button.title=(fold?'Show':'Collapse')+' channel buttons';
 button.setAttribute('aria-label',button.title);
 positionDock();
}
function setLayout(mode){
 const panel=document.querySelector('aside'),floating=mode==='focus';
 if(floating===focused()&&panel.hidden===(mode!=='standard'))return;
 dockSettings(false);
 panel.hidden=mode!=='standard';
 dock.hidden=!floating;
 const button=$('focus');
 button.classList.toggle('on',floating);
 button.setAttribute('aria-pressed',floating);
 button.title=floating?'Restore sidebar (1)':'Focus mode with floating channels (2)';
 button.setAttribute('aria-label',button.title);
 button.innerHTML=icon(floating?'sidebar':'layers')+'<span>'+(floating?'Sidebar':'Focus')+'</span>';
 $('full').classList.toggle('on',mode==='full');
 $('full').setAttribute('aria-pressed',mode==='full');
 if(floating){
  mixer.append($('channelPanel'));
  $('dockChips').before($('mixEditor'));
 }else{
  panel.append($('channelPanel'));
  $('lensControls').before($('mixEditor'));
 }
 comparisonUI();
 resize(true);
 positionDock();
}
$('focus').onclick=()=>setLayout(focused()?'standard':'focus');
$('full').onclick=()=>setLayout($('full').classList.contains('on')?'standard':'full');
$('dockFold').onclick=()=>foldDock(!dock.classList.contains('folded'));
$('dockAdjust').onclick=()=>dockSettings(mixer.hidden);
$('dockDone').onclick=()=>{dockSettings(false);$('dockAdjust').focus()};
document.addEventListener('pointerdown',e=>{
 if(!mixer.hidden&&!mixer.contains(e.target)&&!dock.contains(e.target))dockSettings(false)
});

// Fit the dock between the annotation and view controls, or below them on small screens.
function positionDock(){
 if(!focused())return;
 const stage=$('stage'),w=stage.clientWidth,h=stage.clientHeight;
 const tools=$('tools'),utils=$('utils'),roi=$('roiBar');
 const belowTools=utils.offsetLeft-tools.offsetLeft-tools.offsetWidth<480;
 const narrow=w<=710;
 const start=belowTools?roi.offsetLeft+roi.offsetWidth+10:tools.offsetLeft+tools.offsetWidth+10;
 const end=belowTools?w-8:utils.offsetLeft-10;
 const top=narrow?roi.offsetTop+roi.offsetHeight+7:belowTools?roi.offsetTop:tools.offsetTop;
 dock.style.maxWidth=Math.min(1040,narrow?w-16:end-start)+'px';
 const dw=dock.offsetWidth,dh=dock.offsetHeight;
 let x=dockPosition?.x??(narrow?(w-dw)/2:clamp((w-dw)/2,start,end-dw));
 let y=dockPosition?.y??top;
 x=clamp(x,8,Math.max(8,w-dw-8));
 y=clamp(y,8,Math.max(8,h-dh-8));
 // Keep the return control reachable, even after resizing or changing groups.
 if(x+dw>end&&y<utils.offsetTop+utils.offsetHeight+6)y=utils.offsetTop+utils.offsetHeight+6;
 dock.style.left=Math.round(x)+'px';dock.style.top=Math.round(y)+'px';
 if(mixer.hidden)return;
 const below=y+dh+6,above=y-6;
 mixer.style.left=clamp(x+dw-mixer.offsetWidth,8,w-mixer.offsetWidth-8)+'px';
 const down=h-below>=above;
 mixer.style.maxHeight=Math.max(90,(down?h-below:above)-8)+'px';
 mixer.style.top=(down?below:Math.max(8,above-mixer.offsetHeight))+'px';
}
const layoutObserver=new ResizeObserver(()=>{if(focused())requestAnimationFrame(positionDock)});
for(const el of [dock,$('stage'),$('utils'),$('tools')])layoutObserver.observe(el);
grip.onpointerdown=e=>{
 if(e.button!==0||dockDrag)return;
 dockDrag={id:e.pointerId,dx:e.clientX-dock.offsetLeft,dy:e.clientY-dock.offsetTop};
 grip.setPointerCapture(e.pointerId);
};
grip.onpointermove=e=>{
 if(dockDrag?.id!==e.pointerId)return;
 dockPosition={x:e.clientX-dockDrag.dx,y:e.clientY-dockDrag.dy};
 positionDock()
};
grip.onlostpointercapture=()=>{dockDrag=null};
grip.ondblclick=()=>{dockPosition=null;positionDock()};
grip.onkeydown=e=>{
 if(e.key==='Enter'||e.key===' '){e.preventDefault();grip.ondblclick();return}
 const delta={ArrowUp:[0,-20],ArrowDown:[0,20],ArrowRight:[20,0],ArrowLeft:[-20,0]}[e.key];
 if(!delta)return;
 e.stopPropagation();e.preventDefault();
 dockPosition={x:dock.offsetLeft+delta[0],y:dock.offsetTop+delta[1]};
 positionDock()
};
