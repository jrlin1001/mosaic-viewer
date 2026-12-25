'use strict';
const $=id=>document.getElementById(id);
const dialog=document.querySelector('dialog'), aside=document.querySelector('aside');
const icons={
 plus:'M12 5v14M5 12h14',close:'m6 6 12 12M18 6 6 18',dots:'M5 12h.2M12 12h.2M19 12h.2',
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
function notify(text){
 clearTimeout(timer);$('notice').textContent=text;$('notice').hidden=false;
 timer=setTimeout(()=>$('notice').hidden=true,4600);
}
let nodes=[],images=[],byId=new Map(),place='all',selected=null,layout='grid',serial=0;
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
function choose(id){
 place=id;selected=null;$('search').value='';render();
}
function navigation(){
 function entry(id,name,symbol){
  const b=button('',()=>choose(id),place===id?'selected':'',symbol);
  b.title=name;b.append(node('span',name,'clip'),node('span',images.filter(p=>inView(p,id)).length,'count'));
  return b;
 }
 $('shortcuts').replaceChildren(...Object.entries(shortcuts).map(([id,[name,i]])=>entry(id,name,i)));
 function children(parent,container){
  for(const n of nodes.filter(n=>n.parent===parent)){
   container.append(entry(n.id,n.name,n.kind));
   if(n.kind!=='dataset'){
    const inner=node('div','','indent');children(n.id,inner);container.append(inner);
   }
  }
 }
 $('tree').replaceChildren();children(null,$('tree'));
 if(!nodes.length)$('tree').append(button('New project',()=>create('project'),'create','plus'));
}
function photo(pic){
 const p=node('div','','photo');
 if(pic.preview){
  const img=node('img');img.alt='';img.loading='lazy';img.src='view/'+pic.id+'/thumbnail';p.append(img);
 }else p.append(icon('image'));
 return p;
}
function size(bytes){
 return bytes<1e6?Math.ceil(bytes/1000)+' KB':bytes<1e9?(bytes/1e6).toFixed(1)+' MB':(bytes/1e9).toFixed(2)+' GB';
}
function openSource(pic){
 if(pic.status==='Available')window.open('view/'+pic.id+'/', '_blank','noopener');
 else relink(pic);
}
function card(pic){
 const b=button('',()=>{selected=pic.id;showDetails()},'card');
 b.dataset.key=pic.id;b.title=pic.title;b.ondblclick=()=>openSource(pic);
 const body=node('div','','caption'),meta=node('div','','meta');
 meta.append(node('span',pic.kind,'badge'),node('span',pic.kind==='Exhibit'?'Linked tiles':size(pic.bytes)));
 if(pic.status!=='Available')meta.append(node('span',pic.status,'warn'));
 body.append(node('strong',pic.title,'clip'),meta);
 b.append(photo(pic),body);return b;
}
function showDetails(){
 const pic=images.find(p=>p.id===selected);
 aside.hidden=!pic;
 document.querySelectorAll('.card').forEach(el=>el.classList.toggle('chosen',el.dataset.key===selected));
 const d=$('details');d.replaceChildren();
 if(!pic)return;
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
   await api('unlink',{id:pic.id,dataset:key});await refresh();
  }),'icon right','close');
  remove.title='Remove from '+text;remove.setAttribute('aria-label',remove.title);
  row.append(node('span',text,'clip'),remove);row.firstChild.title=text;d.append(row);
 }
 if(!pic.datasets.length)d.append(node('p','Unfiled'));
 d.append(button('Link to dataset',()=>link(pic),'quiet','plus'),label('Tags and notes'),
  node('p',pic.tags||'No tags'),node('p',pic.notes),button('Edit details',()=>edit(pic),'quiet'));
 if(!pic.datasets.length)d.append(button('Forget image',()=>confirmAction('Forget image',
  'Remove the catalog entry, thumbnail, tags and notes? Your source file will stay in place.','Forget',async()=>{
   await api('forget',{id:pic.id});await refresh();
  }),'quiet'));
}
function render(){
 const group=byId.get(place);
 if(!group&&!shortcuts[place])place='all';
 navigation();
 $('heading').textContent=group?.name||shortcuts[place][0];
 $('manage').hidden=!group;$('controls').replaceChildren();
 if(group&&group.kind!=='dataset')$('controls').append(
  button('Folder',()=>create('folder'),'','plus'),button('Dataset',()=>create('dataset'),'','plus'));
 const q=$('search').value.toLowerCase().trim().split(/\s+/);
 const shown=images.filter(p=>{
  if(!inView(p,place))return false;
  const text=[p.title,p.tags,p.notes,p.kind,p.details,p.path].join(' ').toLowerCase();
  return q.every(v=>text.includes(v));
 });
 if($('sort').value==='title')shown.sort((a,b)=>a.title.localeCompare(b.title));
 if($('sort').value==='size')shown.sort((a,b)=>b.bytes-a.bytes);
 if(!shown.some(p=>p.id===selected))selected=null;
 $('total').textContent=shown.length+(shown.length===1?' image':' images');
 $('results').className=layout;
 for(const id of ['grid','list'])$(id).classList.toggle('active',layout===id);
 $('results').replaceChildren(...shown.map(card));
 $('start').hidden=!!images.length||place!=='all';
 if(!shown.length&&$('start').hidden){
  const box=node('div');box.id='empty';
  box.append(node('h2',q[0]?'No matching images':place==='issues'?'All sources available':'No images here yet'));
  if(q[0])box.append(node('p','Try another search or clear the filter.'));
  else if(group)box.append(node('p',group.kind==='dataset'?'Add images here or link an image from All images.':'Create a dataset here, then add images to it.'));
  $('results').append(box);
 }
 showDetails();
}
async function refresh(){
 const ticket=++serial;
 try{
  const data=await api('state');
  if(ticket!==serial)return;
  nodes=data.nodes;images=data.images;byId=new Map(nodes.map(n=>[n.id,n]));render();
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
function destinations(choices,initial,optional){
 const label=node('label','Dataset'),sel=node('select');sel.name='dataset';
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
   await action(Object.fromEntries(new FormData($('form'))));dialog.close();
  }catch(e){$('error').textContent=e.message}
  finally{$('save').disabled=false}
 };
 dialog.showModal();$('inputs').querySelector('input,textarea,select')?.focus();
}
function confirmAction(title,text,submit,action){form(title,[node('p',text)],submit,action)}
function create(kind){
 const name=kind[0].toUpperCase()+kind.slice(1),parent=kind==='project'?null:place;
 form('New '+kind,[field(name+' name','name')],'Create',async fields=>{
  place=await api('create',{kind,parent,...fields});selected=null;$('search').value='';await refresh();
 });
}
$('manage').onclick=()=>{
 const n=byId.get(place);
 form('Manage '+n.kind,[field('Name','name',n.name),
  button('Remove empty '+n.kind,()=>confirmAction('Remove '+n.kind,'Remove '+n.name+' from the library? Only empty containers can be removed.','Remove',async()=>{
   await api('removeNode',{id:n.id});place=n.parent||'all';await refresh();
  }),'quiet')],'Save',async fields=>{await api('rename',{id:n.id,...fields});await refresh()});
};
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
  place=data.dataset||'all';selected=ids[0];$('search').value='';await refresh();
  notify('Catalog updated. Original files are unchanged.');
 });
}
function link(pic){
 const choices=nodes.filter(n=>n.kind==='dataset'&&!pic.datasets.includes(n.id));
 if(!choices.length)return notify('Create a new dataset in a project first.');
 form('Link to dataset',[node('p',pic.title),destinations(choices)],'Link',async data=>{
  await api('link',{id:pic.id,...data});await refresh();notify('Linked without copying files.');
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
$('hide').onclick=()=>{selected=null;showDetails()};
$('grid').onclick=$('list').onclick=e=>{layout=e.currentTarget.id;render()};
$('back').onclick=$('cancel').onclick=()=>dialog.close();
window.onfocus=()=>{if(!dialog.open)refresh()};
refresh();
