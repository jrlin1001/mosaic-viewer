// Run only when updating the checked-in offline TIFF/ZIP readers.
import { build } from 'esbuild';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join, dirname, resolve } from 'node:path';
const here = dirname(fileURLToPath(import.meta.url));
const result = await build({
  stdin: {
    contents: "export {fromBlob} from 'geotiff';export {Unzip,UnzipInflate} from 'fflate';",
    resolveDir: here,
  },
  plugins: [{
    name: 'local-codecs',
    setup(b) {
      // Leave out unused codecs and server-side adapters.
      b.onResolve({filter:/^\.\/(lerc|zstd|webimage|jpeg)\.js$/}, (args) =>
        args.importer.includes('compression') ? {path: args.path, namespace:'unused'} : null);
      b.onLoad({filter:/.*/,namespace:'unused'},()=>({contents:"throw Error('Unsupported TIFF compression');"}));
      b.onResolve({filter:/^(node:)?(fs|http|https|url|util|worker_threads)(\/promises)?$/},
                  args=>({path:args.path,namespace:'unused'}));
    }
  }],
  bundle:true, platform:'browser', format:'iife', globalName:'MosaicCodecs',
  write:false, minify:true, metafile:true, target:'es2021', supported:{'template-literal':false}, legalComments:'inline'
});
const seen = new Set();
let notices = '';
for(const [file, info] of Object.entries(Object.values(result.metafile.outputs)[0].inputs)){
  if(!info.bytesInOutput || !file.includes('node_modules'))continue;
  let base=dirname(resolve(file));
  while(dirname(base)!==base && !['LICENSE','license','LICENSE.md','LICENSE.txt'].some(n=>existsSync(join(base,n))))base=dirname(base);
  const license=['LICENSE','license','LICENSE.md','LICENSE.txt'].find(n=>existsSync(join(base,n)));
  if(!license)throw Error('Missing license for '+file);
  if(seen.has(base))continue;
  seen.add(base);
  const {name,version}=JSON.parse(readFileSync(join(base,'package.json')));
  notices+='\n'+name+' '+version+'\n'+readFileSync(join(base,license),'utf8').replaceAll('*/','* /')+'\n';
}
writeFileSync(join(here,'codecs.js'),'/*! Offline readers\n'+notices+'*/\n'+result.outputFiles[0].text);
