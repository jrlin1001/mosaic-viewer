// Visibility filters are temporary. Authorship and layer membership travel
// with each saved mark, including marks imported from another workstation.
const basicLayer='General',unknownAuthor='Unassigned';
let activeLayer=basicLayer,annotationAuthor=null,layerNames=new Set([basicLayer]);
const hiddenMarks={layer:new Set(),author:new Set(),category:new Set()};
const layerLabel=m=>m.layer||basicLayer;
const authorLabel=m=>m.author||unknownAuthor;
const categoryLabel=m=>managedMark(m)?m.category||uncategorized:'Arrows';
function visibleMark(m){
 return !hiddenMarks.layer.has(layerLabel(m))&&!hiddenMarks.author.has(authorLabel(m))&&!hiddenMarks.category.has(categoryLabel(m))
}
function resetMarkLayers(){
 activeLayer=basicLayer;annotationAuthor=null;layerNames=new Set([basicLayer]);
 for(const set of Object.values(hiddenMarks))set.clear()
}
function annotationTags(layer,author){
 const clean=s=>typeof s==='string'?s.trim().slice(0,100):'';
 return {layer:clean(layer)||basicLayer,author:clean(author)}
}
function tagNewMark(m){
 Object.assign(m,annotationTags(activeLayer,annotationAuthor??personal?.getAuthor()));
 revealMark(m)
}
function revealMark(m){unfilterMark(m);toggleMarks(true)}
function unfilterMark(m){
 hiddenMarks.layer.delete(layerLabel(m));hiddenMarks.author.delete(authorLabel(m));
 hiddenMarks.category.delete(categoryLabel(m))
}
function layerIndicator(){
 updateCounter();
 const n=marks.filter(visibleMark).length;
 $('annotationLayers').title='Annotation layers · '+activeLayer+' · '+(showMarks?n:0)+' of '+marks.length+' visible';
 $('annotationLayers').classList.toggle('on',activeLayer!==basicLayer||Object.values(hiddenMarks).some(set=>set.size))
}
function layerDialog(){
 if(!im||drag)return;
 const preview=document.body.classList.contains('profilePreview');
 const cut=preview?'':'<div class="layerTarget"><label>Draw into<select id="layerChoice"></select></label>'+
  '<label>Author for new marks<input type="text" id="layerAuthor" maxlength="100" placeholder="Optional name"></label></div>'+
  '<div class="row"><input type="text" id="layerName" maxlength="100" placeholder="New layer or condition" aria-label="New layer or condition"><button id="createLayer">Add layer</button></div>';
 modal('Annotation layers','<div id="layerForm">'+cut+
  '<div class="row spread"><strong id="visibleCount"></strong><button id="clearFilters">Show all</button></div>'+
  '<p class="muted">Filters apply across waypoints for this session. Saving or exporting includes hidden marks and author names.</p>'+
  '<div id="filterList"></div>'+(preview?'':'<details id="moveMarks"><summary>Move annotations in this waypoint</summary><div id="markList"></div><button id="moveSelected">Move selected to active layer</button></details>')+
  '<button class="primary" id="layerDone">Done</button></div>');
 const names=new Set(layerNames),authors=new Set(),types=new Set();
 function collect(m){names.add(layerLabel(m));authors.add(authorLabel(m));types.add(categoryLabel(m))}
 for(const [i,w] of steps.entries()){
  if(i===index)marks.forEach(collect);
  else{
   for(const m of areaMarks(w))collect(m);
   for(const a of w.Arrows||[])collect({type:'arrow',...importedVector(a),...annotationTags(a.MosaicLayer,a.MosaicAuthor)})
  }
 }
 if(profilePair)profilePair.marks.forEach(collect);
 function count(){
  put('visibleCount',(showMarks?marks.filter(visibleMark).length:0)+' / '+marks.length+' visible in this view');
  layerIndicator();redraw()
 }
 function render(){
  const list=$('filterList');list.replaceChildren();
  for(const [key,label,items,get] of [['layer','Layer',names,layerLabel],['author','Author',authors,authorLabel],['category','Category',types,categoryLabel]]){
   if(!items.size)continue;
   const heading=document.createElement('h3');heading.textContent=label;list.append(heading);
   const counts=new Map();
   for(const m of marks)counts.set(get(m),1+(counts.get(get(m))||0));
   for(const name of items){
    const row=document.createElement('label'),box=document.createElement('input'),n=document.createElement('small');
    box.type='checkbox';box.dataset.filter=key;box.value=name;box.checked=!hiddenMarks[key].has(name);
    box.onchange=()=>{
     if(box.checked){hiddenMarks[key].delete(name);toggleMarks(true)}else hiddenMarks[key].add(name);
     count()
    };
    n.textContent=counts.get(name)||0;row.append(box,document.createTextNode(name),n);list.append(row)
   }
  }
  if(!preview){
   $('layerChoice').replaceChildren(...Array.from(names,n=>new Option(n,n)));
   $('layerChoice').value=activeLayer;
   const list=$('markList');list.replaceChildren();
   marks.forEach((m,i)=>{
    const row=document.createElement('label'),check=document.createElement('input');
    check.type='checkbox';check.value=i;
    row.append(check,document.createTextNode((m.name||m.text||(isROI(m)?shapeName(m):'Arrow')+' '+(i+1))+' · '+layerLabel(m)));list.append(row)
   });
   $('moveMarks').hidden=!marks.length
  }
  count()
 }
 if(!preview){
  $('layerAuthor').value=annotationAuthor??personal?.getAuthor()??'';
  $('layerAuthor').oninput=e=>annotationAuthor=e.target.value.trim();
  $('layerChoice').onchange=e=>{activeLayer=e.target.value;updateCounter();layerNames.add(activeLayer);layerIndicator()};
  $('createLayer').onclick=()=>{
   const n=$('layerName').value.trim();
   if(!n)return put('error','Enter a layer name.');
   names.add(n);layerNames.add(n);activeLayer=n;
   hiddenMarks.layer.delete(n);$('layerName').value='';put('error','');render()
  };
  $('moveSelected').onclick=()=>{
   const picked=$$('#markList input:checked');
   if(!picked.length)return put('error','Select at least one annotation.');
   for(const input of picked){const m=marks[+input.value];m.layer=activeLayer;unfilterMark(m)}
   toggleMarks(true);changed=true;put('error','');render()
  }
 }
 $('clearFilters').onclick=()=>{for(const set of Object.values(hiddenMarks))set.clear();toggleMarks(true);render()};
 $('layerDone').onclick=()=>$('dlg').close();render()
}
$('annotationLayers').onclick=layerDialog;
