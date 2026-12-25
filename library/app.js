'use strict';
const $=id=>document.getElementById(id);
const dialog=document.querySelector('dialog'), aside=document.querySelector('aside');
const icons={
 cloud:'M7 18a5 5 0 1 1 0-10 6 6 0 0 1 11.6 1.6A4.3 4.3 0 0 1 18 18Z',
 link:'M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2',
 sliders:'M4 6h4m4 0h8M4 12h10m4 0h2M4 18h2m4 0h10M8 4h4v4H8zM14 10h4v4h-4zM6 16h4v4H6z',
 move:'M3 12h17m-6-6 6 6-6 6',undo:'M9 4 3 10l6 6M4 10h10a6 6 0 0 1 6 6v3',
 copy:'M9 9h12v12H9zM5 15H3V3h12v2',remove:'M5 12h14',edit:'M3 21l5-1L21 7l-4-4L4 16zM14 6l4 4',
 plus:'M12 5v14M5 12h14',close:'m6 6 12 12M18 6 6 18',dots:'M5 12h1M12 12h1M19 12h1',
 project:'M3 7h18v13H3zM3 7V4h7l3 3',folder:'M2 6h8l2 2h10l-3 12H4z',
 dataset:'m3 7 9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4',
 sample:'M5 3h14v18H5zM9 8h6M9 12h6M9 16h3',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
 list:'M4 5h1m4 0h11M4 12h1m4 0h11M4 19h1m4 0h11',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 image:'M3 4h18v16H3zM3 17l6-6 5 5 3-3 4 4M15 8h1v1h-1z',
 inbox:'M3 13 6 4h12l3 9v7H3zM3 13h5l2 3h4l2-3h5',
 warn:'M12 3 2 20h20zM12 9v4m0 3v.5',
 refresh:'M20 11a8 8 0 1 0-2 6M20 5v6h-6',open:'M10 4H4v16h16v-6M14 4h6v6m0-6L10 14',
 download:'M12 3v12M7 10l5 5 5-5M4 15v5h16v-5'
};
function icon(name){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
 svg.innerHTML='<path d="'+icons[name]+'" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>';
 return svg;
}
document.querySelectorAll('[data-i]').forEach(e=>e.prepend(icon(e.dataset.i)));
function node(tag,text='',cls=''){
 const el=document.createElement(tag);el.textContent=text;el.className=cls;return el;
}
function button(text,action,cls='',symbol){
 const el=node('button',text,cls);el.type='button';el.onclick=action;
 if(symbol)el.prepend(icon(symbol));return el;
}
async function api(op,data){
 const response=await fetch(op,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(!response.ok)throw Error(await response.text());
 return response.json();
}
let timer;
function notify(text,offerUndo=false){
 clearTimeout(timer);$('notice').textContent=text;$('notice').hidden=false;
 const info=historyTop;
 if(offerUndo&&info)$('notice').append(button('Undo',()=>undo(info)));
 timer=setTimeout(()=>$('notice').hidden=true,4600);
}
let sharedMode=false, nodes=[],images=[],byId=new Map(),place='all',layout='grid',serial=0;
const shortcuts={all:['All images','grid'],unfiled:['Unfiled','inbox'],issues:['Check files','warn']};
function pathOf(n){return n.parent?pathOf(byId.get(n.parent))+' / '+n.name:n.name}
function below(key,id){
 for(let n=byId.get(key);n;n=byId.get(n.parent))if(n.id===id)return true;
 return false;
}
function inView(pic,id){
 if(id==='all')return true;
 if(id==='unfiled')return !pic.datasets.length;
 if(id==='issues')return pic.status!=='Available';
 return pic.datasets.some(key=>below(key,id));
}
let picked=new Set(),anchor=null,shown=[],historyTop=null,drag=null;
const narrow=matchMedia('(max-width: 1099px)');
function choose(id){
 place=id;resetSelection();$('search').value='';$('workspace').scrollTop=0;render();
}
function navigation(){
 // Count each image once per ancestor even if links share a folder.
 const counts=new Map();
 for(const pic of images){
  const visited=new Set();
  for(const key of pic.datasets){
   for(let n=byId.get(key);n&&!visited.has(n.id);n=byId.get(n.parent)){
    visited.add(n.id);counts.set(n.id,(counts.get(n.id)||0)+1);
   }
  }
 }
 function entry(id,name,symbol){
  const b=button('',()=>choose(id),place===id?'selected':'',symbol);
  const n=byId.get(id);
  const count=n?(counts.get(id)||0):images.filter(p=>inView(p,id)).length;
  b.title=n?pathOf(n):name;b.append(node('span',name,'clip'),node('span',count,'count'));
  if(n&&!sharedMode){
   b.dataset.node=id;b.oncontextmenu=e=>collectionMenu(e,n);
   if(n.kind!=='project')draggable(b,()=>({collection:n}));
   b.ondragover=e=>{
    if(!accepts(n))return;
    e.preventDefault();
    e.dataTransfer.dropEffect=drag.collection||dropMode(e)==='move'?'move':'copy';
    b.classList.add('target');
   };
   b.ondragleave=e=>{if(!b.contains(e.relatedTarget))b.classList.remove('target')};
   b.ondrop=e=>{
    if(!accepts(n))return;
    e.preventDefault();
    const current=drag;endDrag();
    if(current.collection)moveCollection(current.collection,n);
    else organize(dropMode(e),current.pics,n);
   };
  }
  return b;
 }
 $('shortcuts').replaceChildren(...Object.entries(shortcuts).map(([id,[name,i]])=>entry(id,name,i)));
 const groups=new Map();
 for(const n of nodes){
  if(!groups.has(n.parent))groups.set(n.parent,[]);
  groups.get(n.parent).push(n);
 }
 function children(parent,container){
  for(const n of groups.get(parent)||[]){
   container.append(entry(n.id,n.name,n.kind));
   if(groups.has(n.id)){
    const inner=node('div','','indent');children(n.id,inner);container.append(inner);
   }
  }
 }
 $('tree').replaceChildren();children(null,$('tree'));
 if(!sharedMode&&!nodes.length)$('tree').append(button('New project',()=>create('project'),'create','plus'));
 const crumbs=$('crumbs');crumbs.replaceChildren();
 for(let n=byId.get(place);n?.parent;n=byId.get(n.parent)){
  const parent=byId.get(n.parent);
  crumbs.prepend(button(parent.name,()=>choose(parent.id),'quiet'),node('span','/'));
 }
}
function accepts(n){
 if(!drag)return false;
 const item=drag.collection;
 if(item)return n.kind!=='dataset'&&n.id!==item.parent&&!below(n.id,item.id);
 return n.kind==='dataset'&&place!==n.id;
}
function dropMode(e){
 return byId.get(place)?.kind==='dataset'&&!e.ctrlKey&&!e.metaKey?'move':'copy';
}
function draggable(el,payload){
 el.draggable=true;
 el.ondragstart=e=>{
  drag=payload();closeMenu();
  e.dataTransfer.effectAllowed=drag.collection?'move':'copyMove';
  e.dataTransfer.setData('text/plain',drag.collection?.name||drag.pics.length+' selected');
  for(const b of document.querySelectorAll('[data-node]')){
   if(accepts(byId.get(b.dataset.node)))b.classList.add('eligible');
  }
 };
 el.ondragend=endDrag;
}
function endDrag(){
 drag=null;
 document.querySelectorAll('.eligible,.target').forEach(b=>b.classList.remove('eligible','target'));
}
function photo(pic){
 const p=node('div','','photo');
 if(pic.preview){
  const img=node('img');img.alt='';img.draggable=false;img.loading='lazy';img.src='view/'+pic.id+'/thumbnail';p.append(img);
 }else p.append(icon('image'));
 return p;
}
function size(bytes){
 return bytes<1e6?Math.ceil(bytes/1000)+' KB':bytes<1e9?(bytes/1e6).toFixed(1)+' MB':(bytes/1e9).toFixed(2)+' GB';
}
function openSource(pic){
 if(pic.status==='Available')window.open('view/'+pic.id+'/', '_blank','noopener');
 else if(sharedMode)notify('This story is unavailable. Check Dropbox and sync again.');
 else relink(pic);
}
function resetSelection(){
 picked.clear();anchor=null;aside.classList.remove('expanded');
}
function selection(){return shown.filter(p=>picked.has(p.id))}
function select(pic,e,toggle=false){
 const range=e.shiftKey&&anchor!==null;
 if(!toggle&&!e.ctrlKey&&!e.metaKey)picked.clear();
 if(range){
  const first=shown.findIndex(p=>p.id===anchor),last=shown.indexOf(pic);
  for(const p of shown.slice(Math.min(first,last),Math.max(first,last)+1))picked.add(p.id);
 }else{
  if(picked.has(pic.id))picked.delete(pic.id);
  else picked.add(pic.id);
  anchor=pic.id;
 }
 showDetails();
}
function card(pic){
 const b=node('article','','card');
 b.tabIndex=0;b.dataset.key=pic.id;b.title=pic.title;b.setAttribute('aria-label',pic.title);
 b.onclick=e=>select(pic,e);
 b.ondblclick=e=>{if(!e.ctrlKey&&!e.metaKey&&!e.shiftKey)openSource(pic)};
 b.onkeydown=e=>{
  if(e.target!==b)return;
  if(e.key===' '){e.preventDefault();select(pic,e,true)}
  if(e.key==='Enter')openSource(pic);
 };
 if(!sharedMode){
  b.oncontextmenu=e=>imageMenu(e,pic);
  draggable(b,()=>({pics:picked.has(pic.id)?selection():[pic]}));
 }
 const check=node('input','','check');check.type='checkbox';
 check.setAttribute('aria-label','Select '+pic.title);
 check.onclick=e=>{e.stopPropagation();select(pic,e,true)};
 const more=button('',e=>{e.stopPropagation();imageMenu(e,pic)},'icon more','dots');
 more.setAttribute('aria-label','Actions for '+pic.title);
 more.ondblclick=check.ondblclick=e=>e.stopPropagation();
 const body=node('div','','caption'),meta=node('div','','meta');
 meta.append(node('span',pic.kind,'badge'),node('span',pic.kind==='Exhibit'?'Linked tiles':size(pic.bytes)));
 if(pic.status!=='Available')meta.append(node('span',pic.status,'warn'));
 body.append(node('strong',pic.title,'clip'),meta);
 more.hidden=sharedMode; b.append(check,photo(pic),body,more);return b;
}
function showDetails(){
 const pics=selection(),pic=pics.length===1?pics[0]:null;
 document.querySelectorAll('.card').forEach(el=>{
  const active=picked.has(el.dataset.key);
  el.classList.toggle('chosen',active);el.querySelector('input').checked=active;
 });
 $('selectAll').disabled=!shown.length;
 $('selectAll').checked=!!pics.length&&pics.length===shown.length;
 $('selectAll').indeterminate=!!pics.length&&pics.length<shown.length;
 $('total').textContent=pics.length?pics.length+' selected':shown.length+(shown.length===1?' image':' images');
 const bar=$('selection');bar.replaceChildren();
 $('filters').hidden=!!pics.length;
 if(pics.length){
  if(!sharedMode)bar.append(...actions(pics));
  if(pic&&narrow.matches)bar.append(button('Details',()=>aside.classList.add('expanded')));
  const clear=button('',()=>{resetSelection();showDetails()},'icon','close');
  clear.title='Clear selection (Esc)';clear.setAttribute('aria-label','Clear selection');bar.append(clear);
 }
 bar.hidden=!pics.length;
 if(!pic)aside.classList.remove('expanded');
 aside.hidden=!images.length;
 $('inspector').textContent=pic?'Image details':pics.length?'Selection':'Organize images';
 $('hide').hidden=!pic;
 const d=$('details');d.replaceChildren();
 if(sharedMode){
  $('inspector').textContent='Shared story';
  if(!pic){d.append(node('p','Select a story to see its metadata or double-click to open it. Shared records are read only.'));return}
  d.append(photo(pic),node('h2',pic.title));
  if(pic.status==='Available')d.append(button('Open in Mosaic',()=>openSource(pic),'primary','open'));
  else d.append(node('p','File unavailable. Check Dropbox and sync again.'));
  d.append(node('div','Datasets','label'));
  for(const id of pic.datasets)d.append(node('p',pathOf(byId.get(id))));
  for(const [label,value] of [['Tags',pic.tags],['Notes',pic.notes],['Image',pic.details]]){
   if(value)d.append(node('div',label,'label'),node('p',value));
  }
  return;
 }
 if(!pic){
  if(pics.length){
   d.append(node('h2',pics.length+' images selected'),node('p',commonSources(pics).length?
    'Choose Move to change one dataset link for each image, or copy links to keep every current assignment.':
    'These images have no shared dataset here. Copy links to file them together, or select images from a single dataset to move them.'));
   for(const item of pics.slice(0,6))d.append(node('div',item.title,'summary clip'));
   if(pics.length>6)d.append(node('p','+ '+(pics.length-6)+' more'));
  }else{
   for(const [i,title,text] of [
    ['grid','Select images','Tick the boxes or use Ctrl / ⌘ and Shift to select several images. Double-click to open one.'],
    ['move','Drag to a dataset','Start in a dataset to move links. From other views, dragging adds links. Review before saving.'],
    ['folder','Move a collection','Drag a folder or dataset to a project or folder. Right-click for more options.']]){
    const row=node('div',title,'tip row');row.prepend(icon(i));d.append(row,node('p',text));
   }
  }
  return;
 }
 const label=t=>node('div',t,'label');
 d.append(photo(pic),node('h2',pic.title));
 if(pic.status==='Available'){
  d.append(button('Open in Mosaic',()=>openSource(pic),'primary','open'));
  if(!pic.preview)d.append(node('p','A preview will appear after the image opens.'));
 }else d.append(node('p',pic.status+' source. Check the file or relink it.'));
 d.append(label('Source'),node('p',pic.kind+' · '+(pic.kind==='Exhibit'?'Linked tiles':size(pic.bytes))+' · '+pic.status),
  node('p',pic.path),button('Relink file',()=>relink(pic),'quiet'));
 if(pic.details)d.append(label('Display preview'),node('p',pic.details));
 d.append(label('Datasets'));
 for(const key of pic.datasets){
  const row=node('div','','row'),text=pathOf(byId.get(key));
  const remove=button('',()=>confirmAction('Remove link','Remove from '+text+'? The image and its original files will stay in place.','Remove link',async()=>{
   await change('unlink',{id:pic.id,dataset:key},'Removed link');
  }),'icon right','close');
  remove.title='Remove from '+text;remove.setAttribute('aria-label',remove.title);
  row.append(node('span',text,'clip'),remove);row.firstChild.title=text;d.append(row);
 }
 if(!pic.datasets.length)d.append(node('p','Unfiled'));
 if(pic.kind==='Mosaic HTML'&&!document.body.classList.contains('collaborator'))
  d.append(button('Copy rendering settings',()=>copyRendering(pic),'','sliders'));
 d.append(button('Link to dataset',()=>link(pic),'quiet','plus'),label('Tags and notes'),
  node('p',pic.tags||'No tags'),node('p',pic.notes),button('Edit details',()=>edit(pic),'quiet'));
 if(!pic.datasets.length)d.append(button('Forget image',()=>confirmAction('Forget image',
  'Remove the catalog entry, thumbnail, tags and notes? Your source file will stay in place.','Forget',async()=>{
   await change('forget',{id:pic.id},'Removed catalog entry');
  }),'quiet'));
}
function render(){
 const group=byId.get(place);
 if(!group&&!shortcuts[place])place='all';
 navigation();
 $('heading').textContent=group?.name||shortcuts[place][0];
 $('manage').hidden=sharedMode||!group;$('controls').replaceChildren();
 if(!sharedMode&&group?.parent)$('controls').append(button('Move '+group.kind,()=>moveCollection(group),'','move'));
 if(!sharedMode&&group&&group.kind!=='dataset')$('controls').append(
  button('Folder',()=>create('folder'),'','plus'),button('Dataset',()=>create('dataset'),'','plus'));
 const q=$('search').value.toLowerCase().trim().split(/\s+/);
 shown=images.filter(p=>{
  if(!inView(p,place))return false;
  const text=[p.title,p.tags,p.notes,p.kind,p.details,p.path].join(' ').toLowerCase();
  return q.every(v=>text.includes(v));
 });
 if($('sort').value==='title')shown.sort((a,b)=>a.title.localeCompare(b.title));
 if($('sort').value==='size')shown.sort((a,b)=>b.bytes-a.bytes);
 const visible=new Set(shown.map(p=>p.id));
 picked=new Set([...picked].filter(id=>visible.has(id)));
 if(!visible.has(anchor))anchor=null;
 $('filterBar').hidden=!images.length;
 $('undo').disabled=!historyTop;
 $('undo').title=historyTop?'Undo “'+historyTop.label+'” (Ctrl / ⌘ Z)':'No organization changes to undo';
 $('results').className=layout;
 for(const id of ['grid','list'])$(id).classList.toggle('active',layout===id);
 $('results').replaceChildren(...shown.map(card));
 $('start').hidden=sharedMode||!!images.length||place!=='all';
 if(!shown.length&&$('start').hidden){
  const box=node('div');box.id='empty';
  box.append(node('h2',q[0]?'No matching images':place==='issues'?'All sources available':'No images here yet'));
  if(q[0])box.append(node('p','Try another search or clear the filter.'));
  else if(sharedMode)box.append(node('p','No shared stories here yet.'));
  else if(group)box.append(node('p',group.kind==='dataset'?'Add images here or link an image from All images.':'Create a dataset here, then add images to it.'));
  $('results').append(box);
 }
 showDetails();
}
async function refresh(){
 const ticket=++serial;
 try{
  const data=await api(sharedMode?'shared-view':'state');
  if(ticket!==serial)return;
  historyTop=data.undo;nodes=data.nodes;images=data.images;byId=new Map(nodes.map(n=>[n.id,n]));render();
 }catch(e){notify('Cannot refresh the catalog. Check the launcher window. '+e.message)}
}
function field(caption,name,value='',rows=0){
 const wrap=node('label',caption),input=node(rows?'textarea':'input');
 input.id=name;input.name=name;input.value=value;input.maxLength=rows?5000:160;
 if(rows)input.rows=rows;
 wrap.append(input);return wrap;
}
function picker(input,multiple){
 return button('Browse this computer',async e=>{
  const el=e.currentTarget;el.disabled=true;
  try{
   const paths=await api('browse',{});
   if(!multiple&&paths.length>1)throw Error('Select one source.');
   if(paths.length)input.value=paths.join('\n');
  }catch(e){$('error').textContent=e.message}finally{el.disabled=false}
 },'','folder');
}
function destinations(choices,initial,optional,caption='Dataset',name='dataset'){
 const label=node('label',caption),sel=node('select');sel.name=name;
 if(optional)sel.add(new Option('Unfiled',''));
 for(const n of choices)sel.add(new Option(pathOf(n),n.id));
 if(initial)sel.value=initial;
 label.append(sel);return label;
}
function form(title,fields,submit,action){
 $('dialogTitle').textContent=title;$('inputs').replaceChildren(...fields);$('error').textContent='';
 $('save').textContent=submit;$('save').disabled=false;
 $('form').onsubmit=async e=>{
  e.preventDefault();$('save').disabled=true;$('error').textContent='';
  try{
   const next=await action(Object.fromEntries(new FormData($('form'))));dialog.close();
   if(typeof next==='function')next();
  }catch(e){$('error').textContent=e.message}
  finally{$('save').disabled=false}
 };
 dialog.showModal();$('inputs').querySelector('input,textarea,select')?.focus();
}
function confirmAction(title,text,submit,action){form(title,[node('p',text)],submit,action)}
function create(kind,container=place){
 const name=kind[0].toUpperCase()+kind.slice(1),parent=kind==='project'?null:container;
 form('New '+kind,[field(name+' name','name')],'Create',async fields=>{
  place=await api('create',{kind,parent,...fields});resetSelection();$('search').value='';await refresh();
 });
}
function commonSources(pics){
 // Limit moves to the collection being viewed. Other memberships are independent.
 return nodes.filter(n=>n.kind==='dataset'&&(!byId.has(place)||below(n.id,place))&&
  pics.every(p=>p.datasets.includes(n.id)));
}
function actions(pics){
 const move=button('Move to…',()=>organize('move',pics),'','move');
 const copy=button(pics.length===1?'Copy link to…':'Copy links to…',()=>organize('copy',pics),'','copy');
 const remove=button('Remove',()=>organize('remove',pics),'remove','remove');
 if(!commonSources(pics).length){
  move.disabled=remove.disabled=true;
  move.title=remove.title='Select images with a shared dataset to move or remove links.';
 }
 const actions=[move,copy,remove];
 if(!document.body.classList.contains('collaborator')&&pics.some(p=>p.kind==='Mosaic HTML')){
  actions.push(button('Apply rendering…',()=>renderOptions(pics),'','sliders'));
 }
 return actions;
}
async function change(op,data,message){
 const result=await api(op,data);
 await refresh();
 notify(message||result,true);
}
function organize(mode,pics,target){
 const sources=commonSources(pics),datasets=nodes.filter(n=>n.kind==='dataset');
 if(!datasets.length)return notify('Create a dataset inside a project first.');
 const summary=node('p',pics.length===1?pics[0].title:pics.length+' selected images');
 if(target&&pics.every(pic=>pic.datasets.includes(target.id))&&!sources.some(n=>n.id!==target.id)){
  return notify('All selected images are already linked here.');
 }
 const fields=[summary],hint=node('p','','hint');
 const from=destinations(sources,null,false,'From','source');
 const to=destinations([],null,false,'To');
 const source=from.lastChild,dest=to.lastChild;
 if(target&&sources.some(n=>n.id!==target.id))source.value=sources.find(n=>n.id!==target.id).id;
 const labels={move:'Move',copy:'Copy link',remove:'Remove link'};
 if(pics.length>1){labels.copy+='s';labels.remove+='s'}
 if(mode!=='remove'&&sources.length){
  const toggle=node('div','','switch row');
  for(const key of ['move','copy']){
   const item=button(labels[key],()=>{mode=key;update()});
   item.dataset.action=key;toggle.append(item);
  }
  fields.push(toggle);
 }
 fields.push(from,to,hint);
 function update(){
  for(const b of $('inputs').querySelectorAll('[data-action]'))b.setAttribute('aria-pressed',b.dataset.action===mode);
  from.hidden=mode==='copy';to.hidden=mode==='remove';
  const preferred=datasets.find(n=>pics.some(pic=>!pic.datasets.includes(n.id)));
  const desired=dest.value||target?.id||preferred?.id;
  dest.replaceChildren();
  for(const n of datasets){
   if(mode==='move'&&source.value===n.id)continue;
   dest.add(new Option(pathOf(n),n.id));
  }
  if([...dest.options].some(o=>o.value===desired))dest.value=desired;
  const existing=pics.filter(p=>p.datasets.includes(dest.value)).length;
  const needsTarget=mode!=='remove'&&!dest.value;
  const allLinked=mode==='copy'&&existing===pics.length;
  $('save').disabled=needsTarget||allLinked;
  $('save').textContent=labels[mode];
  let text=mode==='copy'?'All current links will stay in place.':mode==='move'?
   'Only the link under “From” will move. Other dataset links will stay in place.':
   'Only the selected dataset links will be removed. Images with no remaining links will appear in Unfiled.';
  if(needsTarget)text='Create another dataset first.';
  else if(allLinked)text='Already linked here. Choose another dataset.';
  else if(mode!=='remove'&&existing)text+=' Existing links will be kept without duplicates.';
  hint.textContent=text+' Original files stay in place.';
 }
 source.onchange=dest.onchange=update;
 form(mode==='remove'?'Remove from dataset':'Organize images',fields,labels[mode],async data=>{
  await change('arrange',{...data,mode,images:pics.map(p=>p.id)});
 });
 update();
 (mode==='remove'||(!from.hidden&&sources.length>1)?source:dest).focus();
}
function moveCollection(n,target){
 const choices=nodes.filter(item=>item.kind!=='dataset'&&item.id!==n.parent&&!below(item.id,n.id));
 if(!choices.length)return notify('Create another project or folder outside this collection first.');
 form('Move '+n.kind,[node('p',pathOf(n)),destinations(choices,target?.id,false,'Move to','destination'),
  node('p','All contents move together. Original files stay in place.','hint')],'Move',async data=>{
  await change('moveNode',{id:n.id,parent:n.parent,...data});
 });
}
function removeCollection(n){
 const wasCurrent=place===n.id;
 confirmAction('Remove '+n.kind,'Remove '+n.name+' from the library? Only empty collections can be removed.','Remove',async()=>{
  await change('removeNode',{id:n.id},'Removed '+n.name);
  if(wasCurrent&&n.parent)choose(n.parent);
 });
}
function closeMenu(){$('menu').hidden=true}
function menuAt(e,items){
 e.preventDefault();
 const menu=$('menu'),rect=e.currentTarget.getBoundingClientRect();
 menu.replaceChildren(...items);menu.hidden=false;
 const x=e.type==='contextmenu'&&e.clientX?e.clientX:rect.left;
 const y=e.type==='contextmenu'&&e.clientY?e.clientY:rect.bottom;
 menu.style.left=Math.max(6,Math.min(x,innerWidth-menu.offsetWidth-8))+'px';
 menu.style.top=Math.max(6,Math.min(y,innerHeight-menu.offsetHeight-8))+'px';
 menu.querySelector('button:enabled')?.focus({preventScroll:true});
}
function imageMenu(e,pic){
 if(!picked.has(pic.id)){resetSelection();picked.add(pic.id);anchor=pic.id;showDetails()}
 const pics=selection(),items=actions(pics);
 if(pics.length===1)items.unshift(button(pic.status==='Available'?'Open in Mosaic':'Relink file',()=>openSource(pic),'','open'),
  button('Edit details',()=>edit(pic),'','edit'));
 if(pics.length===1&&pic.kind==='Mosaic HTML'&&!document.body.classList.contains('collaborator'))
  items.unshift(button('Copy rendering settings',()=>copyRendering(pic),'','copy'));
 menuAt(e,items);
}
function collectionMenu(e,n){
 const items=[];
 if(n.kind!=='project')items.push(button('Move to…',()=>moveCollection(n),'','move'));
 if(n.kind!=='dataset')for(const k of ['folder','dataset'])items.push(button('New '+k,()=>create(k,n.id),'',k));
 items.push(button('Rename',()=>form('Rename '+n.kind,[field('Name','name',n.name)],'Save',async fields=>{
  await api('rename',{id:n.id,...fields});await refresh();
 }),'','edit'),button('Remove empty '+n.kind,()=>removeCollection(n),'remove','remove'));
 menuAt(e,items);
}
$('manage').onclick=e=>collectionMenu(e,byId.get(place));
$('menu').onclick=closeMenu;
document.addEventListener('pointerdown',e=>{if(!$('menu').contains(e.target))closeMenu()});
document.addEventListener('focusin',e=>{if(!$('menu').contains(e.target))closeMenu()});
document.addEventListener('scroll',closeMenu,true);
window.addEventListener('resize',closeMenu);
function selectAll(value){
 resetSelection();
 if(value){picked=new Set(shown.map(p=>p.id));anchor=shown[0]?.id??null}
 showDetails();
}
$('selectAll').onchange=e=>selectAll(e.target.checked);
async function undo(info){
 if(!info||$('undo').disabled)return;
 $('undo').disabled=true;
 try{
  await api('undo',{token:info.token});
  notify('Undid “'+info.label+'”');
 }catch(err){notify(err.message)}
 await refresh();
}
$('undo').onclick=()=>undo(historyTop);
document.addEventListener('keydown',e=>{
 if(dialog.open)return;
 if(e.key==='Escape'&&!$('menu').hidden){closeMenu();return}
 if(e.target.matches('input:not([type=checkbox]),select,textarea'))return;
 if(e.key==='Escape'){resetSelection();showDetails()}
 if(!(e.ctrlKey||e.metaKey)||e.shiftKey||e.altKey)return;
 if(e.key.toLowerCase()==='a'){e.preventDefault();selectAll(true)}
 if(e.key.toLowerCase()==='z'){e.preventDefault();if(!e.repeat)undo(historyTop)}
});
narrow.onchange=showDetails;
function add(sample=false){
 const target=byId.get(place),isGroup=target&&target.kind!=='dataset';
 const choices=nodes.filter(n=>n.kind==='dataset'&&(!isGroup||below(n.id,target.id)));
 if(isGroup&&!choices.length)return notify('Create a dataset in this project or folder first.');
 const fields=[],paths=field('Full paths, one per line','paths','',4);
 if(!sample){
  paths.lastChild.maxLength=100000;
  fields.push(node('p','Link OME-TIFFs, Mosaic 2.0 HTML, story ZIPs or exhibit.json. Originals stay in place.'),
   picker(paths.lastChild,true),paths);
 }else fields.push(node('p','Add CRC01 colorectal tissue and XT344 kidney xenograft from the included examples.'));
 fields.push(destinations(choices,isGroup?choices[0].id:target?.id,!isGroup));
 form(sample?'Sample images':'Add images',fields,sample?'Load examples':'Add images',async data=>{
  if(!sample)data.paths=data.paths.split(/\r?\n/).filter(s=>s.trim());
  const ids=await api(sample?'examples':'add',data);
  place=data.dataset||'all';resetSelection();picked.add(ids[0]);anchor=ids[0];$('search').value='';await refresh();
  notify('Catalog updated. Original files are unchanged.');
 });
}
function link(pic){
 const choices=nodes.filter(n=>n.kind==='dataset'&&!pic.datasets.includes(n.id));
 if(!choices.length)return notify('Create a new dataset in a project first.');
 form('Link to dataset',[node('p',pic.title),destinations(choices)],'Link',async data=>{
  await change('link',{id:pic.id,...data},'Linked without copying files.');
 });
}
function edit(pic){
 const tags=field('Tags, separated by commas','tags',pic.tags);tags.lastChild.maxLength=600;
 form('Edit image details',[field('Display name','title',pic.title),tags,field('Catalog notes','notes',pic.notes,4),
  node('p','These details apply wherever this image is linked. Story edits are saved separately using Export story in Mosaic.')],'Save',async data=>{
  await api('edit',{id:pic.id,...data});await refresh();
 });
}
function relink(pic){
 const path=field('Full path','path',pic.path,2);
 form('Relink file',[node('p','Confirm the correct source for '+pic.title+'. This updates every dataset link and clears the preview.'),
  picker(path.lastChild,false),path],'Confirm source',async data=>{await api('relink',{id:pic.id,...data});await refresh()});
}
$('add').onclick=$('firstAdd').onclick=()=>add();
$('try').onclick=$('samples').onclick=()=>add(true);
$('refresh').onclick=refresh;
$('project').onclick=()=>create('project');
$('search').oninput=$('sort').onchange=render;
$('hide').onclick=()=>{resetSelection();showDetails()};
$('grid').onclick=$('list').onclick=e=>{layout=e.currentTarget.id;render()};
$('back').onclick=$('cancel').onclick=()=>dialog.close();
document.onvisibilitychange=()=>{if(!document.hidden&&!dialog.open&&!drag)refresh()};
refresh();

// Folder import is a separate workflow. The launcher holds the preview so paths
// and image data never have to be uploaded from the browser.
$('folderImport').onclick=()=>importFolder();
function importFolder(sharedPath=''){
 const parent=byId.get(place);
 const initial=sharedPath?null:parent?.kind==='dataset'?parent.parent:parent?.id;
 const location=destinations(nodes.filter(n=>n.kind!=='dataset'),initial,true,'Destination','parent');
 location.lastChild.options[0].text='Use folder name as project';
 const path=field('Folder path','folderPath',sharedPath);
 const input=path.lastChild;
 input.placeholder='Paste a full path or browse below';input.maxLength=32767;input.required=true;
 const copies=node('label','','compareCopies'),check=node('input');
 check.type='checkbox';check.checked=true;check.id='compareCopies';
 copies.append(check,'Skip identical copies at other paths');
 const browse=button('Browse folders',async()=>{
  browse.disabled=true;
  try{
   const value=await api('browse',{folder:true});
   if(value)input.value=value;
  }catch(err){if(active)$('error').textContent=err.message}
  finally{browse.disabled=false}
 },'','folder');
 const intro=node('p','Scan this folder and its subfolders for standalone Mosaic HTML stories. You can review the datasets before saving.');
 const settings=node('div');
 settings.append(intro,path,browse,location,copies,node('p','Paths already in the library are always skipped. Original files stay in place.','hint'));
 const report=node('div');report.id='folderReport';report.setAttribute('aria-live','polite');
 const submit=$('save'),back=$('back'),cancel=$('cancel'),err=$('error');
 let active=true,phase='setup',token=null,canSave=false;
 function controls(stage,title,ok,backLabel){
  phase=stage;$('dialogTitle').textContent=title;
  submit.textContent=ok;submit.hidden=!ok;submit.disabled=!ok;
  back.hidden=!backLabel;back.textContent=backLabel;
  cancel.hidden=stage==='importing';settings.hidden=stage!=='setup';
  err.textContent='';report.replaceChildren();
 }
 function close(){
  if(phase==='importing')return;
  if(phase==='scanning'&&token)api('folder',{action:'cancel',token}).catch(()=>{});
  active=false;
  dialog.classList.remove('importDialog');dialog.oncancel=null;
  cancel.hidden=back.hidden=submit.hidden=false;
  back.textContent='Cancel';back.onclick=cancel.onclick=()=>dialog.close();
  dialog.close();
 }
 function setup(){
  controls('setup',sharedPath?'Import from Dropbox':'Import folder','Scan folder','Cancel');token=null;
  input.focus();
 }
 function progress(data){
  const saving=phase==='importing';
  const total=saving?data.ready:data.found;
  const bar=node('progress');
  bar.setAttribute('aria-label',saving?'Saving stories':'Scanning folder');
  if(total&&(saving||data.done)){bar.max=total;bar.value=data.done}
  const label=saving?'Processed '+data.done+' of '+total:
   data.done?'Checked '+data.done+' of '+total:'Found '+data.found+' HTML files';
  report.replaceChildren(node('strong',label),bar,node('p',data.current,'clip'));
  if(data.skipped||data.errors)report.append(node('p',data.skipped+' skipped · '+data.errors+' errors'));
 }
 function group(title,rows,opened=false){
  if(!rows.length)return;
  const block=node('details');block.open=opened;
  const list=node('div','','reportRows');
  for(const [file,reason] of rows.slice(0,100)){
   const row=node('div','','reportRow');
   row.append(node('strong',file),node('span',reason));list.append(row);
  }
  if(rows.length>100)list.append(node('p','The full list is in the downloadable report.'));
  block.append(node('summary',title+' ('+rows.length+')'),list);report.append(block);
 }
 function results(data){
  const preview=data.phase==='review',failed=data.phase==='failed';
  canSave=preview&&data.ready>0;
  controls(data.phase,failed?'Import interrupted':preview?'Review folder':'Import complete',
   canSave?'Import '+data.ready+(data.ready===1?' story':' stories'):'Done',preview||failed?'Back':'');
  if(failed)err.textContent=data.failure;
  const stats=node('div','','stats');
  for(const [count,name] of [[preview?data.ready:data.added,preview?'Ready':'Imported'],[data.skipped,'Skipped'],[data.errors,'Errors']]){
   const cell=node('div');cell.append(node('strong',count),node('span',name));stats.append(cell);
  }
  report.append(stats);
  const destination=location.lastChild.value?location.lastChild.selectedOptions[0].text:'';
  if(preview&&canSave)report.append(node('p',destination?'Create or reuse these datasets under '+destination+'.':'Matching projects and datasets will be reused.'));
  if(preview&&!data.ready)report.append(node('p',data.found?'No new stories to import.':'No HTML files found in this folder or its subfolders.'));
  if(!preview&&data.added)report.append(node('p','Stories were linked in place. You can open them from the project tree.'));
  const routes=data.datasets.map(([name,n])=>[name,n+(n===1?' story':' stories')]);
  if(preview)group('Destination datasets',routes,true);
  group('Files needing attention',data.issues,true);
  group('Duplicates skipped',data.duplicates);
  if(preview)group('Stories ready to import',data.files);
  if(!preview)group('Planned datasets',routes);
  const download=button('Download report',()=>{
   const lines=['Mosaic Library 0.7.0',input.value,location.lastChild.selectedOptions[0].text,
    data.found+' HTML files, '+data.added+' imported, '+data.skipped+' skipped, '+data.errors+' errors',data.failure];
   for(const [heading,rows] of [['Planned datasets',routes],['Ready',data.files||[]],['Imported files',data.imported||[]],['Errors',data.issues],['Skipped',data.duplicates]]){
    lines.push('',heading);for(const [a,b] of rows)lines.push(a+'  —  '+b);
   }
   const a=node('a');a.href=URL.createObjectURL(new Blob([lines.join('\r\n')],{type:'text/plain;charset=utf-8'}));
   a.download='Mosaic-import-report.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  },'quiet','download');
  report.append(download);
 }
 async function run(action){
  const saving=action==='import';
  controls(saving?'importing':'scanning',saving?'Importing stories':'Scanning folder','',saving?'':'Stop scan');
  progress({done:0,found:0,ready:0,current:'Preparing folder…'});
  try{
   let data=await api('folder',{action,token,path:input.value,parent:location.lastChild.value,compare:check.checked});
   token=data.token;
   while(['scanning','importing'].includes(data.phase)){
    if(!active){await api('folder',{action:'cancel',token});return}
    progress(data);
    await new Promise(resolve=>setTimeout(resolve,240));
    if(!active)return;
    data=await api('folder',{action:'status',token});
   }
   if(!active)return;
   if(data.phase==='cancelled')return close();
   if(data.added){
    resetSelection();place=data.location;$('search').value='';$('workspace').scrollTop=0;
    await refresh();
    if(sharedPath)checkShare();
   }
   results(data);
  }catch(error){
   if(!active)return;
   setup();err.textContent=error.message;
   if(saving)await refresh();
  }
 }
 $('inputs').replaceChildren(settings,report);
 $('form').onsubmit=e=>{
  e.preventDefault();
  if(phase==='setup')run('scan');
  else if(phase==='review'&&canSave)run('import');
  else if(phase!=='scanning')close();
 };
 back.onclick=()=>['review','failed'].includes(phase)?setup():close();
 cancel.onclick=close;dialog.oncancel=e=>{e.preventDefault();close()};
 dialog.classList.add('importDialog');dialog.showModal();setup();
}
