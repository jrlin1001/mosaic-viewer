// Studio takes the same project state as the live viewer. Text from exhibits is always
// assigned to textContent / value, never interpreted as markup.
const studioPages=[
 ['project','sliders','Project'],['sources','folder','Open'],['url','link','From URL'],
 ['waypoints','book','Waypoints'],['mixes','layers','Groups'],['outputs','export','Export']
];
function studio(page='project'){
 if(!im&&!['sources','url'].includes(page))page='sources';
 const active=studioPages.find(([key])=>key===page);
 modal('Mosaic Studio','<div class="studio-layout"><nav aria-label="Studio sections"></nav><div id="studioPage"></div></div>');
 $('dlg').classList.add('studio');
 $('dlgTitle').insertAdjacentHTML('afterbegin',icon('studio'));
 const nav=document.querySelector('.studio-layout nav');
 studioPages.forEach(([key,symbol,label],i)=>{
  if(i===3||i===5)nav.append(document.createElement('hr'));
  const b=document.createElement('button');
  b.id='tab-'+key;b.innerHTML=icon(symbol)+label;
  b.disabled=!im&&!['sources','url'].includes(key);
  b.setAttribute('aria-current',String(key===active[0]));
  b.onclick=()=>{if(page!==key)studio(key)};
  nav.append(b);
 });
 const root=$('studioPage');
 if(page==='project')projectUI(root);
 if(page==='sources')sourcesUI(root);
 if(page==='url'){
  root.innerHTML='<h3>Fetch a Minerva story</h3><p>Inspect a published story, then stream visible tiles or download an offline copy.</p>'+urlInput()+
    '<div class="tip">'+icon('info')+'Opening a URL contacts the selected host. Local images stay on your device.</div>';
  wireURL();$('storyURL').focus();
 }
 if(page==='waypoints')waypointUI(root);
 if(page==='mixes')mixUI(root);
 if(page==='outputs')exportUI(root);
}
function projectUI(root){
 root.innerHTML='<h3>Project settings</h3><div class="summary"><canvas id="thumb" width="224" height="172" aria-label="Current field"></canvas><div><strong id="projectSize" class="clip"></strong><small id="projectCounts"></small><small id="projectMode"></small></div></div>'+
 '<label>Story title<input id="projectTitle" type="text"></label><label>Introduction<textarea id="introduction" rows="2"></textarea></label>'+
 '<div class="row"><label class="grow">Specimen label<input type="text" id="specimen"></label><label class="grow">Pixel size (µm)<input id="calibration" type="number" min="0" step="any" placeholder="Uncalibrated"></label></div>'+
 '<div class="row actions"><button class="primary" id="saveProject">Apply changes</button><button id="projectShot">'+icon('camera')+'Save view as PNG</button></div>'+
 '<div class="tip">'+icon('info')+'Choose Save or Save as before closing the viewer.</div>';
 const crop=Math.min(canvas.width/224,canvas.height/172),cw=crop*224,ch=crop*172;
 $('thumb').getContext('2d').drawImage(canvas,(canvas.width-cw)/2,(canvas.height-ch)/2,cw,ch,0,0,224,172);
 put('projectSize',width.toLocaleString()+' × '+height.toLocaleString()+' pixels');
 put('projectCounts',channels.length+' layers · '+groups.length+' groups · '+steps.length+' waypoints');
 put('projectMode',remote?'Streaming from '+remote.base.host:linked?'Local tile folder':'Offline · Images in memory');
 $('projectTitle').value=ex.Title;$('specimen').value=im.Description||'';
 $('introduction').value=ex.Header||'';
 $('calibration').value=ex.PixelsPerMicron>0?1/ex.PixelsPerMicron:'';
 $('projectShot').onclick=()=>{$('dlg').close();$('snap').click()};
 $('saveProject').onclick=()=>{
  const title=$('projectTitle').value.trim(),mpp=Number($('calibration').value);
  if(!title||!$('calibration').validity.valid||!Number.isFinite(mpp)||mpp<0||mpp&& !Number.isFinite(1/mpp))return put('error','Enter a title and a valid pixel size, or leave the size empty.');
  ex.Title=title;ex.Header=$('introduction').value;im.Description=$('specimen').value.trim();
  ex.PixelsPerMicron=mpp?1/mpp:0;
  document.title=title+' • Mosaic';put('title',title);put('sample',im.Description||im.Name||'Image');
  changed=true;$('dlg').close();redraw();say('Settings applied. Choose Save or Save as to keep changes.');
 };
}
function sourcesUI(root){
 root.innerHTML='<h3>Open or create a story</h3><p>Choose an image source or continue an existing story.</p><div class="studio-grid">'+
  option('pickOME','layers','Build from OME-TIFF','Select markers, colors and a region of interest.')+
  option('pickURL','link','Fetch from URL','Stream a Minerva story or make an offline copy.')+
  option('pickAuthor','book','Minerva Author project','Pair a .story.json file with its original OME-TIFF.')+
  option('pick','folder','Minerva folder','Select an exhibit and its tile folders.')+
  option('upgradeHTML','disk','Upgrade Mosaic HTML','Make a new editable copy of an older embedded HTML story.')+
  option('pickZip','export','Minerva or Mosaic ZIP','Open an archive with exhibit.json and up to 1 GB of tiles.')+
  option('pickImages','image','Aligned image channels','Combine PNG, JPEG or WebP images.')+
  '</div><div class="tip">'+icon('info')+'Local files are processed in this browser. Only URL import uses the network.</div>';
 $('pickURL').onclick=()=>studio('url');
 $('upgradeHTML').onclick=chooseUpgrade;
 bindSources();
}
function action(parent,symbol,label,fn,disabled=false){
 const b=document.createElement('button');
 b.className='icon';b.innerHTML=icon(symbol);b.title=label;b.setAttribute('aria-label',label);
 b.onclick=fn;b.disabled=disabled;parent.append(b);
 return b;
}
function catalogRow(chosen,title,subtitle,fn){
 const row=document.createElement('div');row.className='entry'+(chosen?' chosen':'');
 row.innerHTML='<button class="jump"><strong class="clip"></strong><small class="clip"></small></button>';
 const jump=row.firstChild;jump.firstChild.textContent=title;jump.lastChild.textContent=subtitle;
 jump.title=title;jump.onclick=fn;$('catalog').append(row);
 return row;
}
function waypointUI(root){
 root.innerHTML='<div class="row spread"><h3>Waypoints</h3><button id="captureHere" class="primary">'+icon('plus')+'Add view</button></div>'+
 '<p class="muted">Select a saved view to visit it. Choose the opening waypoint when you export.</p>'+
 '<div class="catalog" id="catalog"></div><div class="row actions"><button id="editHere">'+icon('pen')+'Edit current</button><button id="duplicate">'+icon('copy')+'Duplicate</button></div>';
 $('captureHere').onclick=()=>edit(true);$('editHere').onclick=()=>edit(false);
 $('duplicate').onclick=()=>{
  const copy=clone(steps[index]);copy.MosaicViewId=revisionID();copy.Name=(copy.Name||'Waypoint')+' copy';
  steps.splice(index+1,0,copy);changed=true;visit(index+1);studio('waypoints');
 };
 function move(i,delta){
  const current=steps[index];
  const [step]=steps.splice(i,1);steps.splice(i+delta,0,step);index=steps.indexOf(current);
  changed=true;storyUI();studio('waypoints');$('catalog').children[i+delta].scrollIntoView({block:'nearest'});
 }
 steps.forEach((s,i)=>{
  const name=s.Name||'Waypoint '+(i+1);
  const row=catalogRow(index===i,name,(+savedDegrees(s).toFixed(6))+'° · '+s.Group+(s.MosaicComparison?' / '+s.MosaicComparison.Group:'')+' · '+(s.MosaicFit||!s.Zoom?'Fit image':Number(s.Zoom).toFixed(2)+' zoom'),()=>{visit(i);$('dlg').close()});
  const n=document.createElement('span');n.className='number';n.textContent=pad(i+1);row.prepend(n);
  action(row,'up','Move up '+name,()=>move(i,-1),i===0);
  action(row,'down','Move down '+name,()=>move(i,1),i===steps.length-1);
  action(row,'pen','Edit '+name,()=>{if(i!==index)visit(i);edit(false)});
  action(row,'trash','Delete '+name,()=>{
   if(!confirm('Delete waypoint “'+name+'”?'))return;
   steps.splice(i,1);changed=true;
   if(i===index)visit(Math.min(index,steps.length-1));else{if(i<index)index--;storyUI()}
   studio('waypoints');
  },steps.length===1);
 });
}
function mixUI(root){
 root.innerHTML='<h3>Channel groups</h3><p class="muted">Switch groups without changing the field of view. Adjust the marker mix in the viewer, then save it as a new group.</p>'+
 '<div class="catalog" id="catalog"></div><button id="saveMix" class="primary">'+icon('plus')+'Save current mix</button>';
 $('saveMix').onclick=()=>$('newGroup').click();
 groups.forEach((g,i)=>{
  const row=catalogRow(group===i,g.name,g.ids.map(id=>channels[id].name).join(' · '),()=>{selectGroup(i,false);$('dlg').close()});
  const sw=document.createElement('div');sw.className='swatches';
  for(const col of g.colors){const dot=document.createElement('span');dot.style.background=col;sw.append(dot)}
  row.firstChild.append(sw);
  const uses=steps.filter(s=>s.Group===g.name||s.Lensing?.Group===g.name||s.MosaicComparison?.Group===g.name).length;
  action(row,'pen','Rename '+g.name,()=>{
   modal('Rename group','<label>Group name<input type="text" id="rename"></label><p id="references"></p><button id="applyName" class="primary">Rename group</button>');
   $('rename').value=g.name;put('references',uses+' saved waypoints use this group. Their references will be updated.');
   $('applyName').onclick=()=>{
    const name=$('rename').value.trim();
    if(!name||groups.some((other,j)=>i!==j&&other.name===name))return put('error','Enter a unique name.');
    for(const wp of steps){
     if(wp.Group===g.name)wp.Group=name;
     if(wp.MosaicComparison?.Group===g.name)wp.MosaicComparison.Group=name;
     if(wp.Lensing?.Group===g.name)wp.Lensing.Group=name;
    }
    for(const value of [lens,previousLens,ex.Lensing,comparison])if(value?.Group===g.name)value.Group=name;
    for(const key of ['DefaultGroup','FirstGroup'])if(ex[key]===g.name)ex[key]=name;
    ex.Groups[i].Name=g.name=name;$('groups').options[i].text=name;lensUI();comparisonUI();changed=true;studio('mixes');
   }
  });
  action(row,'trash',uses?'Used by '+uses+' waypoints':'Delete '+g.name,()=>{
   if(!confirm('Remove the group “'+g.name+'”? Its image layers will remain available.'))return;
   groups.splice(i,1);ex.Groups.splice(i,1);$('groups').remove(i);
   for(const key of ['DefaultGroup','FirstGroup'])if(ex[key]===g.name)ex[key]=groups[0].name;
   // Rebuild option values so they always address the corresponding group.
   Array.from($('groups').options).forEach((o,j)=>o.value=j);
   if(i===group)useGroup(0);else if(i<group){group--;$('groups').value=group}
   lensUI();comparisonUI();changed=true;studio('mixes');
  },!!uses||comparison&&(group===i||comparison.Group===g.name)||lens?.Group===g.name||groups.length===1||!!ex.Groups[i].Path);
 });
}
function exportUI(root){
 const choices=remote?option('makeCopy','export','Download for offline use','Choose resolution and fetch all tiles before saving HTML or ZIP.'):
 linked?option('html','export','Save linked HTML','Keep this file beside index.html. To embed the tiles, first reopen the extracted folder using Open.'):
 option('html','export','Single HTML','Include all layers and waypoints in one file. Up to 500 MB of tiles. Base64 adds about 33% to file size.')+
 option('zip','folder','ZIP package','Extract and open index.html. Up to 1 GB of images and fewer than 65,000 tiles.');
 root.innerHTML='<h3>Export story</h3><label>Story title<input type="text" id="exportName"></label><label><input type="checkbox" id="include" checked> Update this waypoint with the current view</label><label><input type="checkbox" id="openHere"> Open the exported story at this waypoint</label>'+
 '<div class="saveoptions">'+choices+option('exportVideo','video','Record video','Record a tour or a manual walkthrough as MP4 or WebM.')+option('json','book','Story settings only','Save exhibit.json without image data.')+'</div>'+
 '<small>Review names, notes and hidden layers before sharing. HTML and ZIP include all channels.</small>';
 $('exportVideo').onclick=()=>{$('dlg').close();videoOptions()};
 $('exportName').value=ex.Title;
 $('openHere').checked=openAtCurrent;
 if(remote)$('makeCopy').onclick=()=>offlinePanel(remote,manifest($('include').checked),true);
 else $('html').onclick=()=>deliver('html');
 if($('zip'))$('zip').onclick=()=>deliver('zip');
 $('json').onclick=()=>saveFile(new Blob([JSON.stringify(manifest($('include').checked),null,2)],{type:'application/json'}),'exhibit.json');
}
$('studio').onclick=()=>studio();
$('list').onclick=()=>studio('waypoints');
$('open').onclick=()=>studio('sources');
$('export').onclick=()=>studio('outputs');
$('fromURL').onclick=()=>studio('url');
$('dlg').addEventListener('cancel',stopJob);
$('close').onclick=()=>{stopJob();$('dlg').close()};
$('tileError').onclick=()=>{
 if(!remote)return;
 modal('Image tiles unavailable','<p id="tileFailure"></p><p>Close this dialog and use the retry icon in the footer to reload missing tiles.</p>');
 put('tileFailure',remote.error||'A tile could not be decoded. Check the image files on '+remote.base.origin+'.');
};
$('retry').onclick=()=>{
 for(const [key,record] of cache)if(record.state<0)cache.delete(key);
 redraw();
};
