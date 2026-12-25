// A second mix on the same, already registered tile grid. Camera and marks are shared.
let comparison=null,editingB=false;
const paneWidth=()=>comparison?W/2:W;
function paneOffset(x){
 return comparison&&x>=W/2?W/2:0;
}
function localX(x){
 // Keep an in-progress stroke in its starting pane even if it crosses the seam.
 const offset=drag?.pane??paneOffset(x);
 return comparison?clamp(x-offset,0,W/2):x;
}
function mixFor(g,saved){
 if(!Array.isArray(saved)||saved.length!==channels.length)return defaultLayers(g);
 return saved.map((l,i)=>({on:!!l?.on,gain:clamp(+l?.gain||0,0,200),color:hex(l?.color,i)}));
}
function secondary(g,saved){
 return {Group:g.name,MosaicLayers:mixFor(g,saved)};
}
function otherGroup(preferred){
 const choices=groups.filter(g=>g!==groups[group]);
 return choices.find(g=>g.name===preferred)||choices.find(g=>/\bH\s*(&|and)\s*E\b/i.test(g.name))||choices[0];
}
function editPane(right){
 editingB=!!comparison&&right;
 $('adjustA').setAttribute('aria-pressed',!editingB);
 $('adjustB').setAttribute('aria-pressed',editingB);
 channelUI();
}
function comparisonUI(){
 const on=!!comparison;
 $('compare').disabled=groups.length<2;
 $('compare').title=groups.length<2?'Save a second group to compare channels.':'Toggle side-by-side view (B)';
 $('compare').setAttribute('aria-pressed',on);
 $('compare').classList.toggle('on',on);
 $('pairControls').hidden=$('mixEditor').hidden=!on;
 $('matchPoint').hidden=true;
 const container=$(on?'slotA':focused()?'dockGroup':'groupHome');
 $('dockGroup').hidden=on;
 if($('groups').parentNode!==container)container.append($('groups'));
 $('groups').setAttribute('aria-label',on?'Left channel group':'Channel group');
 if(on){
  $('compareGroup').replaceChildren(...groups.map(g=>new Option(g.name,g.name)));
  $('compareGroup').value=comparison.Group;
 }
}
function loadComparison(saved){
 const g=groups.find(g=>g.name===saved?.Group);
 comparison=g&&g!==groups[group]?secondary(g,saved.MosaicLayers):null;
 comparisonUI();
 editPane(false);
}
function toggleComparison(){
 if(drag||groups.length<2)return;
 pausePlayback();
 if(comparison)loadComparison(null);
 else{
  const other=otherGroup(lens?.Group);
  if(lens){previousLens=lens;lens=null;lensUI()}
  loadComparison({Group:other.name});
 }
 if(fitMode)fit();else constrain();
}
function swapSides(){
 if(!comparison||drag)return;
 pausePlayback();
 const other=comparison;
 comparison=secondary(groups[group],layers);
 useGroup(groups.findIndex(g=>g.name===other.Group),other.MosaicLayers);
}
function selectGroup(i,right){
 if(!comparison)return useGroup(i);
 if(right){
  if(i===group)return swapSides();
  comparison=secondary(groups[i]);
  comparisonUI();editPane(true);
 }else{
  if(groups[i].name===comparison.Group)return swapSides();
  assignGroup(i);comparisonUI();editPane(false);
 }
}
$('compare').onclick=$('closeCompare').onclick=toggleComparison;
$('swapGroups').onclick=swapSides;
$('adjustA').onclick=()=>{pausePlayback();editPane(false)};
$('adjustB').onclick=()=>{pausePlayback();editPane(true)};
$('compareGroup').onchange=e=>{
 pausePlayback();selectGroup(groups.findIndex(g=>g.name===e.target.value),true);e.target.blur();
};

// A separate DOM crosshair does not alter exported pixels or force a tile redraw.
canvas.addEventListener('pointermove',e=>{
 if(!comparison)return;
 const target=$('matchPoint'),[x,y]=point(e);
 target.hidden=!!drag||x<0||x>width||y<0||y>height;
 if(!target.hidden){
  target.style.left=(e.offsetX+(e.offsetX<W/2?W/2:-W/2))+'px';
  target.style.top=e.offsetY+'px';
 }
});
for(const event of ['pointerleave','pointerdown','pointercancel'])
 canvas.addEventListener(event,()=>{$('matchPoint').hidden=true});

// Add group labels outside the tissue on exported PNGs.
function pairedImage(){
 if(!comparison)return canvas;
 const out=document.createElement('canvas'),dpr=canvas.width/W;
 const bar=Math.ceil(34*dpr);
 out.width=canvas.width;out.height=canvas.height+bar;
 const c=out.getContext('2d');
 c.fillStyle='#181920';c.fillRect(0,0,out.width,bar);
 c.drawImage(canvas,0,bar);
 c.font='600 '+14*dpr+'px Arial';c.textBaseline='middle';
 c.fillStyle='#d0c2ff';c.fillText('A   '+groups[group].name,12*dpr,bar/2,out.width/2-20*dpr);
 c.fillStyle='#98efde';c.fillText('B   '+comparison.Group,out.width/2+12*dpr,bar/2,out.width/2-20*dpr);
 return out;
}
