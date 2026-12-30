// Reproduce the display from the two published demos. Node.js, no dependencies.
// Usage in suite/README.md. The three JPEGs are original tiles, copied byte for byte.
import {readFileSync as read, writeFileSync as write, mkdirSync} from 'node:fs';
import {strict as assert} from 'node:assert';
import {join} from 'node:path';

const [, , story, demo] = process.argv;
const out = new URL('../assets/workflow/', import.meta.url);
mkdirSync(out,{recursive:true});
const html = read(story,'utf8');
const data = JSON.parse(html.match(/id="payload"[^>]*>(.+?)<\/script>/)[1]);
const blocks = [...html.matchAll(/class="mosaic-block">(.+?)<\/script>/g)];
assert.equal(blocks.length,data.tiles.length);
assert.equal(data.exhibit.Images[0].Width,628);
assert.equal(data.exhibit.Images[0].Height,785);
const tissue = data.exhibit.Groups.find(g=>g.Name==='Tissue');
const channels = ['DNA_6','ECAD','CD45'].map(name=>{
  const channel = data.exhibit.Channels.find(c=>c.Name===name);
  const index = data.tiles.findIndex(([k])=>k==='images/'+channel.Path+'/1_0_0.jpg');
  const jpeg = Buffer.from(blocks[index][1].split(',')[1],'base64');
  assert.equal(jpeg.length,data.tiles[index][1]);
  const file = name+'.jpg';
  write(new URL(file,out),jpeg);
  return {label:name==='DNA_6'?'DNA':name, file, color:'#'+tissue.Colors[tissue.Channels.indexOf(name)]};
});

// Work in full-resolution source pixels. Keep holes and count overlapping regions independently.
const geo = JSON.parse(read(join(demo,'Exemplar-001-rois.geojson'),'utf8'));
const regions = geo.features.map(f=>({rings:f.geometry.coordinates,color:f.properties.color,positive:0,total:0}));
function inRing(ring,x,y) {
  let inside=false;
  for(let i=1;i<ring.length;i++){
    const [ax,ay]=ring[i-1], [bx,by]=ring[i];
    if((ay>y)!==(by>y) && x < ax + (bx-ax)*(y-ay)/(by-ay)) inside=!inside;
  }
  return inside;
}
// The published CSV contains simple numeric rows, with a single unquoted cluster label.
const [header,...rows]=read(join(demo,'Exemplar-001.csv'),'utf8').trim().split(/\r?\n/);
const fields=header.split(',');
const binWidth=125, bins=Array(38).fill(0);
const positive=[], other=[];
let union=0, overlap=0;
for(const line of rows){
  const values=line.split(',');
  assert.equal(values.length,fields.length);
  const [xc,yc,intensity,called]=['X_centroid','Y_centroid','CD45','CD45p'].map(k=>Number(values[fields.indexOf(k)]));
  // Convert zero-based indices to pixel centers, as in Mosaic Data and Report.
  const x=xc+.5, y=yc+.5;
  assert.equal(called,Number(intensity>=1500));
  const bin=Math.floor(intensity/binWidth);
  assert(bin>=0 && bin<bins.length);
  bins[bin]++;
  let n=0;
  for (const r of regions) {
    if (!r.rings.reduce((hit,ring)=>hit!==inRing(ring,x,y),false)) continue;
    r.total++;
    r.positive+=called;
    n++;
  }
  if(n) union++;
  if(n>1) overlap++;
  // Round only for display, after assigning ROI membership and gates at full precision.
  (called?positive:other).push(Math.round(x),Math.round(y));
}
console.log(regions.map(r=>[r.positive,r.total]),union,overlap);
assert.deepEqual([rows.length,positive.length/2,union,overlap],[10991,2198,1492,99]);
assert.deepEqual(regions.map(r=>[r.positive,r.total]),[[306,406],[7,221],[212,451],[228,513]]);
write(new URL('field.json',out),JSON.stringify({channels,regions,binWidth,bins,positive,other})+'\n');
