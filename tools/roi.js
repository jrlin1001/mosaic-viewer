// Area marks use unrotated, image-height units internally, like Minerva overlays.
const uncategorized='Unclassified',roiTypes=['box','ellipse','polygon'];
const isArea=m=>roiTypes.includes(m.type);
const validRing=ring=>Array.isArray(ring)&&ring.length>=3&&ring.every(p=>
 Array.isArray(p)&&p.length===2&&p.every(Number.isFinite));
const isColor=s=>typeof s==='string'&&/^#[0-9a-f]{6}$/i.test(s);
let categories=new Map(),activeCategory=uncategorized;

// OMERO vectors retain their source style, IDs and label text across edits.
const managedMark=m=>isROI(m)||!!m.omero;
function importedVector(a){
 if(!a.MosaicVector)return {};
 return {omero:clone(a.MosaicVector),name:a.MosaicName||'',category:a.MosaicCategory||uncategorized};
}
function markColor(m){
 const source=m.omero;
 if(source&&source.originalCategory===m.category&&isColor(source.stroke))return source.stroke;
 return categories.get(m.category)||'#ffe261';
}
function omeroStyle(m){
 const o=m.omero, color=markColor(m);
 const css=(hex,a)=>hex+Math.round(255*clamp(a,0,1)).toString(16).padStart(2,'0');
 ctx.strokeStyle=css(color,o.alpha??1);
 ctx.lineWidth=clamp(o.width||2,.1,100);
 ctx.lineCap=ctx.lineJoin='round';
 ctx.fillStyle=isColor(o.fill)?css(o.fill,o.opacity??1):'transparent';
}
function omeroText(m,x,y){
 const label=m.omero.label;
 if(!label&&m.omero.kind!=='label')return;
 ctx.save();ctx.translate(x,y);upright();
 ctx.fillStyle=markColor(m);ctx.shadowBlur=3;ctx.shadowColor='#000';
 ctx.font='600 14px Arial';ctx.fillText(label||m.name,0,-4);ctx.restore();
}
function drawOmeroVector(m){
 const o=m.omero;
 const pts=o.vertices.map(([x,y])=>[sx(x*height),sy(y*height)]);
 const [x,y]=pts[0];
 ctx.save();omeroStyle(m);
 if(o.kind==='point'){
  ctx.beginPath();ctx.arc(x,y,4,0,2*Math.PI);
  if(!o.fill)ctx.fillStyle=ctx.strokeStyle;
  ctx.fill();ctx.stroke();
 }else if(pts.length>1){
  ctx.beginPath();ctx.moveTo(x,y);
  for(const [u,v] of pts.slice(1))ctx.lineTo(u,v);
  ctx.stroke();
  function head([a,b],[u,v]){
   const r=Math.atan2(v-b,u-a);
   ctx.beginPath();ctx.moveTo(u,v);
   for(const side of [-.4,.4])ctx.lineTo(u-13*Math.cos(r+side),v-13*Math.sin(r+side));
   ctx.fillStyle=ctx.strokeStyle;ctx.fill();
  }
  if(o.start)head(pts[1],pts[0]);
  if(o.end)head(pts.at(-2),pts.at(-1));
 }
 omeroText(m,x,y);ctx.restore();
}

function checkAreas(w){
 requireThat(w.MosaicPaths===undefined||Array.isArray(w.MosaicPaths)&&w.MosaicPaths.every(m=>
  m&&validPath(m.type,m.points)),'Invalid point, line or polyline.');
 for(const a of w.Arrows||[]){
  const o=a.MosaicVector;
  if(o)requireThat(Array.isArray(o.vertices)&&o.vertices.length>0&&o.vertices.every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)),'Invalid imported annotation.');
 }
 requireThat(!w.MosaicEllipses||Array.isArray(w.MosaicEllipses)&&w.MosaicEllipses.every(o=>
  o&&[o.x,o.y,o.u,o.v].every(Number.isFinite)&&o.x!==o.u&&o.y!==o.v),'Invalid ellipse.');
 for(const t of roiTypes)requireThat(!w.MosaicRegionInfo?.[t]||Array.isArray(w.MosaicRegionInfo[t]),'Invalid ROI metadata.');
 for(const info of w.MosaicRegionInfo?.polygon||[]){
  requireThat(!info?.holes||Array.isArray(info.holes)&&info.holes.every(validRing),'Invalid polygon holes.');
 }
}
function initAreas(){
 categories=new Map([[uncategorized,'#ffe261'],['Tumor','#ff6484'],['Stroma','#55d6bf'],['Immune','#70baff'],['Necrosis','#c79aff']]);
 for(const entry of Array.isArray(ex.MosaicCategories)?ex.MosaicCategories:[]){
  if(typeof entry?.name==='string'&&entry.name.trim()&&isColor(entry.color))categories.set(entry.name,entry.color);
 }
 activeCategory=uncategorized;categoryUI();
}
function categoryOptions(select,current){
 select.replaceChildren(...Array.from(categories.keys(),n=>new Option(n,n)));
 select.value=current;
}
function categoryUI(){
 categoryOptions($('roiCategory'),activeCategory);
 $('roiSwatch').style.background=categories.get(activeCategory);updateCounter();
}
function savePalette(){
 ex.MosaicCategories=Array.from(categories,([name,color])=>({name,color}));
 changed=true;categoryUI();redraw();
}
$('roiCategory').onchange=e=>{pausePlayback();activeCategory=e.target.value;categoryUI();e.target.blur()};
function areaMarks(w){
 const result=[];
 function add(type,i,shape){
  const meta=w.MosaicRegionInfo?.[type]?.[i];
  result.push({type,...shape,omero:meta?.omero?clone(meta.omero):undefined,...annotationTags(meta?.layer,meta?.author),name:typeof meta?.name==='string'?meta.name:'',
   category:categories.has(meta?.category)?meta.category:uncategorized,
   holes:type==='polygon'&&meta?.holes?clone(meta.holes):undefined});
 }
 (w.Overlays||[]).forEach((o,i)=>add('box',i,{x:o.x,y:o.y,u:o.x+o.width,v:o.y+o.height}));
 (w.MosaicEllipses||[]).forEach(({x,y,u,v},i)=>add('ellipse',i,{x,y,u,v}));
 (w.MosaicPolygons||[]).forEach((points,i)=>add('polygon',i,{points:clone(points)}));
 for(const path of w.MosaicPaths||[])result.push(pathFields(path));
 return result;
}
function areaFields(){
 const byType=t=>marks.filter(m=>m.type===t);
 return {
  MosaicPaths:marks.filter(isPath).map(pathFields),
  Overlays:byType('box').map(m=>({x:Math.min(m.x,m.u),y:Math.min(m.y,m.v),width:Math.abs(m.x-m.u),height:Math.abs(m.y-m.v)})),
  MosaicEllipses:byType('ellipse').map(({x,y,u,v})=>({x,y,u,v})),
  MosaicPolygons:byType('polygon').map(m=>clone(m.points)),
  MosaicRegionInfo:Object.fromEntries(roiTypes.map(t=>[t,byType(t).map(m=>({
   omero:m.omero?clone(m.omero):undefined,name:m.name||'',layer:layerLabel(m),author:m.author||'',category:m.category||uncategorized,holes:m.holes?clone(m.holes):undefined
  }))]))
 };
}
function bounds(points){
 let x=Infinity,y=Infinity,u=-Infinity,v=-Infinity;
 for(const [px,py] of points){x=Math.min(x,px);y=Math.min(y,py);u=Math.max(u,px);v=Math.max(v,py)}
 return {x,y,u,v};
}
function areaBounds(m){return bounds(m.omero?.vertices||m.points||[[m.x,m.y],[m.u,m.v]])}
function shapeName(m){
 if(isPath(m))return m.type[0].toUpperCase()+m.type.slice(1);
 if(m.omero?.vertices)return m.omero.kind;
 if(m.type==='polygon')return 'Polygon';
 if(m.type==='box')return 'Rectangle';
 return Math.abs(Math.abs(m.x-m.u)-Math.abs(m.y-m.v))*height<1e-6?'Circle':'Oval';
}
function moveArea(x,y){
 x=clamp(x,0,width)/height;y=clamp(y,0,height)/height;
 if(tool==='circle'){
  const {a,b}=drag;
  const r=Math.min(Math.hypot(x-a,y-b),a,b,width/height-a,1-b);
  draft.x=a-r;draft.y=b-r;draft.u=a+r;draft.v=b+r;
 }else{draft.u=x;draft.v=y}
}
function finishArea(e){
 moveArea(...point(e));
 return Math.min(Math.abs(draft.x-draft.u),Math.abs(draft.y-draft.v))*height*scale>=2;
}
function drawArea(m){
 ctx.save();
 const color=categories.get(m.category)||'#ffe261';
 ctx.strokeStyle=color;ctx.fillStyle=color+'1a';ctx.lineWidth=2;ctx.lineJoin=ctx.lineCap='round';
 if(m.omero)omeroStyle(m);
 ctx.beginPath();
 if(m.type==='polygon'){
  for(const ring of [m.points,...(m.holes||[])]){
   ring.forEach(([x,y],i)=>ctx[i?'lineTo':'moveTo'](sx(x*height),sy(y*height)));
   if(m!==draft||tool==='moveMark')ctx.closePath();
  }
 }else{
  const x=sx(m.x*height),y=sy(m.y*height),u=sx(m.u*height),v=sy(m.v*height);
  if(m.type==='box'){if(!m.omero)ctx.setLineDash([7,4]);ctx.rect(x,y,u-x,v-y)}
  else ctx.ellipse((x+u)/2,(y+v)/2,Math.abs(x-u)/2,Math.abs(y-v)/2,0,0,2*Math.PI);
 }
 ctx.fill('evenodd');
 if(!m.omero){ctx.shadowColor='#000';ctx.shadowBlur=3}
 ctx.stroke();
 if(m.omero&&m.omero.label){const b=areaBounds(m);omeroText(m,sx(b.x*height),sy(b.y*height))}
 if(m.type==='polygon'&&m===draft&&tool!=='moveMark'){
  const [a,b]=m.points[0],[u,v]=m.points.at(-1);
  ctx.setLineDash([5,4]);ctx.beginPath();ctx.moveTo(sx(u*height),sy(v*height));ctx.lineTo(sx(a*height),sy(b*height));ctx.stroke();
 }
 ctx.restore();
}

// Source coordinates are in the level-zero image before any crop, pyramid reduction or viewport transform.
function sourceFrame(){
 const r=ex.MosaicRegion||{};
 return {x:r.x??0,y:r.y??0,k:ex.MosaicDownsample??1};
}
function pixelFrame(){
 const [x,y,k]=['roiX','roiY','roiScale'].map(id=>$(id).valueAsNumber);
 requireThat([x,y,k].every(Number.isFinite)&&k>0,'Enter valid offsets and a positive pixel scale.');
 return {x,y,k};
}
function areaRings(m){
 if(isPath(m))return [m.points];
 if(m.type==='polygon')return [m.points,...(m.holes||[])];
 const {x,y,u,v}=areaBounds(m);
 if(m.type==='box')return [[[x,y],[u,y],[u,v],[x,v]]];
 return [Array.from({length:128},(_,i)=>{
  const t=2*Math.PI*i/128;
  return [(x+u+(u-x)*Math.cos(t))/2,(y+v+(v-y)*Math.sin(t))/2];
 })];
}
function exportAreas(format,all,frame){
 const list=[];
 for(const [i,w] of steps.entries()){
  if(i!==index&&!all)continue;
  for(const m of i===index?marks.filter(isROI):areaMarks(w))list.push({m,wp:i+1});
 }
 requireThat(list.length,'Draw or import a point, line or area first.');
 const pixel=([x,y])=>[frame.x+x*height*frame.k,frame.y+y*height*frame.k].map(n=>+n.toFixed(8));
 const csv=format==='csv',qupath=format==='qupath';
 const rows=['roi_id,waypoint,shape,name,category,color,ring,vertex,x,y,layer,author,note,number,length_px,length_um,style'],features=[];
 for(const [i,{m,wp}] of list.entries()){
  const color=m.ink||markColor(m),name=m.name||'',shape=shapeName(m);
  const path=isPath(m),line=path&&m.type!=='point';
  const px=line?pathDistance(m.points):0,ppm=Number(ex.PixelsPerMicron);
  const style=path?pathStyle(m):undefined;
  const distance=line?+(px*frame.k).toFixed(8):'',microns=line&&ppm>0?+(px/ppm).toFixed(8):'';
  if(csv){
   const rings=m.points?areaRings(m):[[[m.x,m.y],[m.u,m.v]]];
   rings.forEach((ring,j)=>ring.forEach((p,v)=>rows.push(
    [i+1,wp,shape,csvField(name),csvField(m.category),color,j,v,...pixel(p),csvField(layerLabel(m)),csvField(m.author||''),
     csvField(m.note),m.number||'',distance,microns,style?csvField(JSON.stringify(style)):''].join(',')
   )));
  }else{
   const coordinates=path?(line?m.points.map(pixel):pixel(m.points[0])):areaRings(m).map((ring,j)=>{
    const pts=ring.map(pixel);
    // Exterior rings are counterclockwise in the numeric x/y plane.
    const area=pts.reduce((s,[x,y],k)=>{const [a,b]=pts[(k+1)%pts.length];return s+x*b-y*a},0);
    if((area<0)===(j===0))pts.reverse();
    return [...pts,pts[0]];
   });
   const geometry={type:path?(line?'LineString':'Point'):'Polygon',coordinates};
   const properties={name,layer:layerLabel(m),author:m.author||'',category:m.category,color,shape,waypoint:wp};
   if(path)Object.assign(properties,{note:m.note||'',number:m.number,mosaicStyle:style});
   if(line)Object.assign(properties,{length_px:distance,...(microns===''?{}:{length_um:microns})});
   if(qupath){
    if(m.type==='ellipse')geometry.isEllipse=true;
    const rgb=color.slice(1).match(/../g).map(h=>parseInt(h,16));
    properties.objectType='annotation';properties.color=rgb;
    if(m.category!==uncategorized)properties.classification={name:m.category,color:rgb};
   }
   features.push({type:'Feature',geometry,properties});
  }
 }
 const body=csv?rows.join('\r\n')+'\r\n':JSON.stringify({type:'FeatureCollection',features});
 saveFile(new Blob([body],{type:csv?'text/csv;charset=utf-8':'application/geo+json'}),
  stem()+'-'+(all?'all':'wp'+(index+1))+'-rois'+(csv?'.csv':qupath?'.qupath.geojson':'.geojson'));
}
function csvField(value){
 let s=String(value??'');
 if(/^[\s]*[=+@-]/.test(s)||s.startsWith("'"))s="'"+s;
 return '"'+s.replaceAll('"','""')+'"';
}
function csvRows(text){
 const rows=[];let row=[],cell='',quoted=false;
 for(let i=0;i<=text.length;i++){
  const c=text[i]??'\n';
  if(c==='"'){
   if(quoted&&text[i+1]==='"'){cell+='"';i++}
   else quoted=!quoted;
  }else if(!quoted&&(c===','||c==='\r'||c==='\n')){
   row.push(cell);cell='';
   if(c!==','){if(row.some(s=>s.trim()))rows.push(row);row=[]}
  }else cell+=c;
 }
 requireThat(!quoted&&rows.length>1,'Invalid CSV. Use the Mosaic ROI CSV headers and one row per vertex.');
 return rows;
}
function readCSV(text){
 const [header,...rows]=csvRows(text),byId=new Map();
 const names=header.map(s=>s.trim().toLowerCase());
 const id=names.includes('roi_id')?'roi_id':'id';
 requireThat([id,'x','y'].every(n=>names.includes(n)),'CSV needs roi_id, x and y columns. Export a Mosaic CSV for a template.');
 for(const row of rows){
  const get=k=>row[names.indexOf(k)]??'';
  const field=k=>get(k).replace(/^'(?='|\s*[=+@-])/,'');
  const key=get(id),n=Number(get('ring')||0);
  requireThat(key&&get('x').trim()&&get('y').trim()&&Number.isInteger(n)&&n>=0&&n<10000,'Missing CSV coordinates or invalid ring.');
  if(!byId.has(key))byId.set(key,{note:field('note'),number:Number(get('number')),
   style:get('style')?JSON.parse(get('style')):undefined,layer:field('layer'),author:field('author'),shape:get('shape')||'Polygon',name:field('name'),category:field('category'),color:get('color'),rings:new Map()});
  const item=byId.get(key);
  if(!item.rings.has(n))item.rings.set(n,[]);
  const ring=item.rings.get(n),i=Number(get('vertex')||ring.length);
  requireThat(Number.isSafeInteger(i)&&i>=0,'Invalid CSV vertex index.');
  ring.push({i,p:[Number(get('x')),Number(get('y'))]});
 }
 return Array.from(byId.values(),item=>{
  const rings=[...item.rings].sort(([a],[b])=>a-b).map(([,vertices])=>vertices.sort((a,b)=>a.i-b.i).map(v=>v.p));
  return {...item,rings};
 });
}
function roiColor(value){
 if(isColor(value))return value.toLowerCase();
 if(Number.isInteger(value))return '#'+(value&0xffffff).toString(16).padStart(6,'0');
 if(Array.isArray(value)&&value.length>=3&&value.every(c=>Number.isInteger(c)&&c>=0&&c<=255))
  return '#'+value.slice(0,3).map(c=>c.toString(16).padStart(2,'0')).join('');
}
function readGeoJSON(text,stats){
 const data=JSON.parse(text),items=[];
 const features=Array.isArray(data)?data:data?.type==='FeatureCollection'?data.features:[data];
 requireThat(Array.isArray(features),'Invalid GeoJSON collection.');
 for(const f of features){
  const g=f?.type==='Feature'?f.geometry:f,p=f?.properties||{},c=p.classification;
  const object=p.objectType??p.object_type;
  if((object&&object!=='annotation')||!['Polygon','MultiPolygon','Point','MultiPoint','LineString','MultiLineString'].includes(g?.type)||
     g.plane?.z||g.plane?.t){stats.skipped++;continue}
  const category=(typeof c==='string'?c:c?.name||c?.names?.join(': '))||p.category||p.class;
  const color=roiColor(c?.color??c?.colorRGB)||roiColor(p.color)||roiColor(p.stroke);
  if(!g.type.endsWith('Polygon')){
   const dot=g.type.endsWith('Point');
   const parts=g.type.startsWith('Multi')?g.coordinates:[g.coordinates];
   for(const part of parts){
    const shape=dot?'Point':part.length===2&&p.shape!=='Polyline'?'Line':'Polyline';
    items.push({shape,rings:[dot?[part]:part],layer:p.layer,author:p.author,name:p.name||p.label,
     category,color,note:p.note,number:p.number,style:p.mosaicStyle})
   }
   continue
  }
  for(const rings of g.type==='Polygon'?[g.coordinates]:g.coordinates){
   const shape=g.isEllipse?'Oval':pathTypes.includes(String(p.shape).toLowerCase())?'Polygon':p.shape;
   items.push({rings,shape,layer:p.layer,author:p.author,name:p.name||p.label,category,color});
  }
 }
 return items;
}
function readAreas(text,csv,frame){
 const stats={skipped:0,outside:0,partial:0},added=[],palette=new Map(categories);
 const used=new Set(marks.filter(isROI).map(m=>m.category));
 for(const w of steps)for(const t of roiTypes)for(const meta of w.MosaicRegionInfo?.[t]||[])used.add(meta?.category);
 for(const w of steps)for(const m of w.MosaicPaths||[])used.add(m.category);
 const items=csv?readCSV(text):readGeoJSON(text,stats);
 requireThat(items.length<=10000,'Choose up to 10,000 annotations at a time.');
 const point=p=>{
  requireThat(Array.isArray(p)&&Number.isFinite(p[0])&&Number.isFinite(p[1]),'Invalid ROI vertex.');
  const xy=[(p[0]-frame.x)/frame.k/height,(p[1]-frame.y)/frame.k/height];
  requireThat(xy.every(v=>Number.isFinite(v)&&Math.abs(v)<1e8),'Invalid coordinate range.');
  return xy;
 };
 for(const item of items){
  requireThat(Array.isArray(item.rings)&&item.rings.length,'Missing ROI boundary.');
  const kind=String(item.shape||'').trim().toLowerCase();
  const path=pathTypes.includes(kind);
  const rings=item.rings.map(ring=>{
   requireThat(Array.isArray(ring)&&ring.length>=(kind==='point'?1:2),'Incomplete ROI boundary.');
   const pts=ring.map(point),last=pts.at(-1);
   if(!path&&last[0]===pts[0][0]&&last[1]===pts[0][1])pts.pop();
   return pts;
  });
  const [points,...holes]=rings;
  const b=bounds(points);
  if(path)requireThat(!holes.length&&validPath(kind,points),'Check the vertex count and length of the point or line.');
  else requireThat(b.x<b.u&&b.y<b.v,'An ROI has zero width or height.');
  if(path?(b.u<0||b.v<0||b.x>width/height||b.y>1):(b.u<=0||b.v<=0||b.x>=width/height||b.y>=1)){stats.outside++;continue}
  if(b.x<0||b.y<0||b.u>width/height||b.v>1)stats.partial++;
  // QuPath writes rectangles as a closed polygon without a shape hint.
  const rect=!item.shape&&points.length===4&&new Set(points.map(p=>p.join(','))).size===4&&
   points.every(([x,y],i)=>{
    const [u,v]=points[(i+1)%4];
    return (x===u||y===v)&&(x===b.x||x===b.u)&&(y===b.y||y===b.v);
   });
  const shape=rect?'rectangle':String(item.shape||'Polygon').toLowerCase();
  const isOval=['circle','oval','ellipse'].includes(shape);
  const isBox=['rectangle','box','rect'].includes(shape);
  if(csv)requireThat(path||isOval||isBox||shape==='polygon','Use point, line, polyline, rectangle, circle, oval or polygon.');
  if(csv&&(isBox||isOval))requireThat(points.length===2&&!holes.length,'Use two opposite bounding corners for a CSV rectangle, circle or oval.');
  const simple=!holes.length&&(isOval||isBox);
  if(!path&&!simple)requireThat(rings.every(validRing),'A polygon needs at least three vertices per ring.');
  const category=String(item.category||'').trim()||uncategorized;
  const color=roiColor(item.color);
  const name=String(item.name||'').trim();
  requireThat(category.length<=160&&name.length<=512,'An ROI name or category is too long.');
  if(!palette.has(category))palette.set(category,color||hex('',palette.size));
  else if(color&&palette.get(category)!==color){
   if(!used.has(category))palette.set(category,color);
   else stats.conflict=true;
  }
  used.add(category);
  added.push({...annotationTags(item.layer||activeLayer,item.author),category,name,...(path?
    {type:kind,points,...pathStyle(item.style||{}),note:String(item.note||'').slice(0,2048),
     number:kind==='point'&&Number.isSafeInteger(item.number)&&item.number>0?item.number:undefined}
    :simple?{type:isOval?'ellipse':'box',...b}:{type:'polygon',points,holes})});
 }
 requireThat(palette.size<=1024,'Too many categories. Filter the annotation file.');
 return {added,palette,stats};
}

function roiPanel(){
 modal('ROIs and measurements',
  '<div id="roiEditor"><div class="row"><select id="categoryList" aria-label="Drawing category"></select>'+
  '<input id="categoryColor" type="color" aria-label="Category color"><button id="newCategory">+ Category</button></div>'+
  '<div class="row" id="categoryForm" hidden><input id="categoryName" type="text" maxlength="160" placeholder="New category name" aria-label="New category name">'+
  '<input id="newColor" type="color" aria-label="New category color" value="#ca92ff"><button id="createCategory">Add</button></div>'+
  '<div class="row spread"><strong id="roiCount"></strong><button id="saveRegions">Save waypoint…</button></div>'+
  '<details id="pointCounts" hidden></details><label class="lengthToggle"><input type="checkbox" id="showLengths"> Show measurement labels in this session</label>'+
  '<div id="areaList"></div><p class="muted">Choose the pen icon to edit a point or line. Use Move (G) on the image to drag a mark or vertex. Save the waypoint before leaving.</p>'+
  '<div class="row spread"><strong>Import &amp; export</strong><button id="readRegions">Import file</button></div>'+
  '<input id="roiFile" type="file" hidden accept=".csv,.geojson,.json"><div id="roiPreview" hidden><p id="roiSummary"></p>'+
  '<button class="primary" id="appendRegions">Add to current view</button></div>'+
  '<label><input type="checkbox" id="allRegions"> Export all waypoints, including current edits</label>'+
  '<div class="row" id="roiExports"><button id="roiCSV">CSV</button><button id="roiGeo">GeoJSON</button><button id="roiQuPath">QuPath GeoJSON</button></div>'+
  '<details><summary id="roiCoordinates"></summary><p class="muted">Unrotated pixels from the upper left. Check the source offset and downsampling before exchanging cropped or reduced images. Use 0, 0 and 1 for viewer pixels.</p>'+
  '<div class="numbers"><label>Origin X<input type="number" id="roiX" step="any"></label><label>Origin Y<input type="number" id="roiY" step="any"></label><label>Downsample<input type="number" id="roiScale" step="any" min="0"></label></div></details></div>');
 $('showLengths').checked=showLengths;$('showLengths').onchange=e=>{showLengths=e.target.checked;redraw()};
 const list=$('areaList'),picker=$('categoryList'),file=$('roiFile'),color=$('categoryColor');
 let revision=0;
 const frame=sourceFrame();
 $('roiX').value=frame.x;$('roiY').value=frame.y;$('roiScale').value=frame.k;
 function frameLabel(){
  put('roiCoordinates','Pixel coordinates · origin ('+$('roiX').value+', '+$('roiY').value+') · ×'+$('roiScale').value);
 }
 frameLabel();
 function resetPreview(){revision++;$('roiPreview').hidden=true;$('appendRegions').onclick=null;put('error','')}
 for(const id of ['roiX','roiY','roiScale'])$(id).oninput=()=>{resetPreview();frameLabel()};
 function refresh(){
  resetPreview();categoryOptions(picker,activeCategory);color.value=categories.get(activeCategory);
  const areas=marks.filter(managedMark);
  put('roiCount',areas.length+' ROI'+(areas.length===1?'':'s')+' in this view');
  pointSummary($('pointCounts'));list.replaceChildren();
  if(ex.SlideportROIReport){
   const r=ex.SlideportROIReport,p=document.createElement('p');p.className='muted';
   p.textContent='At import · '+r.imported+' shapes included · '+r.skipped+' skipped · '+r.source;
   list.append(p);
  }
  if(!areas.length)list.textContent='Draw or import points, lines or regions.';
  // Keep large imports usable without creating thousands of select elements.
  let shown=0;
  function more(){
   for(const m of areas.slice(shown,shown+50)){
    const row=document.createElement('div');row.className='row';
    row.innerHTML='<span class="roiDot"></span><input type="text" maxlength="512"><select></select>';
    const [dot,label,choice]=row.children;
    label.placeholder=shapeName(m)+' '+(++shown);label.value=m.name||'';
    label.setAttribute('aria-label','Name of '+label.placeholder);
    label.oninput=()=>{m.name=label.value;changed=true;redraw()};
    dot.style.background=m.ink||markColor(m);
    categoryOptions(choice,m.category);choice.setAttribute('aria-label','Category of '+label.placeholder);
    choice.onchange=()=>{m.category=choice.value;dot.style.background=categories.get(m.category);resetPreview();changed=true;pointSummary($('pointCounts'));updateCounter();redraw()};
    if(isPath(m))action(row,'pen','Edit '+label.placeholder,()=>penDialog(m));
    action(row,'return','Locate '+label.placeholder,()=>{
     const {x,y,u,v}=areaBounds(m),[w,h]=rotatedBounds((u-x)*height,(v-y)*height);
     fitMode=false;cx=(x+u)*height/2;cy=(y+v)*height/2;scale=m.type==='point'?Math.max(scale,home()*4):.74*Math.min(paneWidth()/w,H/h);
     revealMark(m);constrain();$('dlg').close();
    });
    action(row,'trash','Remove '+label.placeholder,()=>{
     marks.splice(marks.indexOf(m),1);changed=true;storyUI();refresh();redraw();
    });
    list.append(row);
    if(m.omero){
     const o=m.omero,details=document.createElement('details'),title=document.createElement('summary');
     title.textContent='ROI '+o.roi+' · Shape '+o.shape+' · '+o.kind+(m.author?' · '+m.author:'');
     details.append(title);
     for(const [key,heading] of [['label','Display label'],['description','Description']]){
      const field=document.createElement(key==='label'?'input':'textarea');
      field.maxLength=key==='label'?512:4096;field.placeholder=heading;
      field.setAttribute('aria-label',heading+' for shape '+o.shape);
      field.value=o[key]||'';
      field.oninput=()=>{o[key]=field.value;if(key==='label'&&!isArea(m))m.text=field.value;changed=true;redraw()};
      details.append(field);
     }
     list.append(details);
    }
    if(isPath(m)){
     const info=document.createElement('small');info.className='pathInfo';
     info.textContent=[shapeName(m),m.number?'#'+m.number:'',layerLabel(m),m.type==='point'?'':lengthText(pathDistance(m.points)),m.note].filter(Boolean).join(' · ');
     list.append(info)
    }
   }
   if(shown<areas.length){
    const next=document.createElement('button');next.textContent='Show more';next.onclick=()=>{next.remove();more()};list.append(next);
   }
  }
  more();
 }
 picker.onchange=()=>{activeCategory=picker.value;color.value=categories.get(activeCategory);categoryUI()};
 color.onchange=()=>{
  for(const m of marks)if(m.omero&&m.category===activeCategory)m.omero.stroke=color.value;
  categories.set(activeCategory,color.value);savePalette();refresh()
 };
 $('newCategory').onclick=()=>{const form=$('categoryForm');form.hidden=!form.hidden;if(!form.hidden)$('categoryName').focus()};
 $('createCategory').onclick=()=>{
  const name=$('categoryName').value.trim();
  if(!name||categories.has(name))return put('error','Enter a unique category name.');
  categories.set(name,$('newColor').value);activeCategory=name;
  $('categoryName').value='';$('categoryForm').hidden=true;savePalette();refresh();
 };
 $('saveRegions').onclick=()=>edit(false);
 $('readRegions').onclick=()=>file.click();
 file.onchange=async()=>{
  const source=file.files[0];file.value='';if(!source)return;
  resetPreview();
  const version=revision;
  try{
   requireThat(source.size<=20e6,'Choose an ROI file smaller than 20 MB.');
   const text=await source.text();
   if(version!==revision||!file.isConnected||!$('dlg').open)return;
   const {added,palette,stats}=readAreas(text.replace(/^\uFEFF/,''),/\.csv$/i.test(source.name),pixelFrame());
   $('roiPreview').hidden=false;
   put('roiSummary',added.length+(added.some(isPath)?' annotations':' areas')+' to add to this waypoint · '+stats.skipped+' unsupported · '+stats.outside+' outside the image · '+stats.partial+' partially visible.'+
    (stats.conflict?' Existing category colors take precedence.':''));
   $('appendRegions').disabled=!added.length;
   $('appendRegions').onclick=()=>{
    marks.push(...added);added.forEach(unfilterMark);categories=palette;savePalette();toggleMarks(true);storyUI();$('dlg').close();
    say('Added '+added.length+' ROIs. Save the waypoint to retain them.');
   };
  }catch(e){if(file.isConnected)problem(e)}
 };
 for(const [id,format] of [['roiCSV','csv'],['roiGeo','geojson'],['roiQuPath','qupath']]){
  $(id).onclick=()=>{try{put('error','');exportAreas(format,$('allRegions').checked,pixelFrame())}catch(e){problem(e)}};
 }
 refresh();
}
$('roiManager').onclick=roiPanel;
