'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const {performance}=require('node:perf_hooks');
const root=path.join(__dirname,'..'),main=fs.readFileSync(path.join(root,'a/main.js'),'utf8'),worker=fs.readFileSync(path.join(root,'a/search-worker.js'),'utf8');
const coreStart='const searchFold=',coreEnd='const textByLang=new Map();';
const mainCore=main.slice(main.indexOf(coreStart),main.indexOf(coreEnd,main.indexOf(coreStart))).trim();
const workerCore=worker.slice(worker.indexOf(coreStart),worker.indexOf('const indexes=new Map();')).trim();
assert.equal(mainCore,workerCore,'worker and fallback core drift');
const foldLine=worker.split('\n').find(l=>l.startsWith('const fold='));
const context={performance,setTimeout,console};
vm.createContext(context);
vm.runInContext(foldLine+'\n'+workerCore+'\nthis.engine={searchFold,buildSearchIndex,scanSearchIndex};',context);
const engine=context.engine;
const mock={performance,setTimeout,console,requests:[],self:{postMessage(m){mock.messages.push(m)}},messages:[]};
mock.fetch=async (url,options)=>{
 assert.equal(options.cache,'default');mock.requests.push(url);
 assert.match(url,/^\/search-(ar|en|de|id)\.json$/);
 return {ok:true,json:async()=>JSON.parse(fs.readFileSync(path.join(root,url.slice(1)),'utf8'))};
};
vm.createContext(mock);vm.runInContext(worker,mock);
function plain(x){return JSON.parse(JSON.stringify(x))}
function reference(lines,raw,terms){
 const hits=[];
 for(const [p,entries] of Object.entries(lines)){
  let best=null,score=0;
  for(const [loc,orig] of entries){
   const norm=engine.searchFold(orig),n=norm.includes(raw)?30:terms.length>1&&terms.every(t=>norm.includes(t))?12:0;
   if(n>score){best=[loc,orig,norm];score=n;if(n===30)break}
  }
  if(!best)continue;
  const [loc,orig,norm]=best,at=Math.max(0,norm.indexOf(terms[0])),ratio=orig.length/Math.max(1,norm.length);
  let start=Math.max(0,Math.floor(at*ratio)-42);
  if(start>0)start=Math.max(0,orig.lastIndexOf(' ',start)+1);
  let end=Math.min(orig.length,start+150);
  if(end<orig.length&&orig.lastIndexOf(' ',end)>start+75)end=orig.lastIndexOf(' ',end);
  hits.push({p,loc,score,snippet:(start?'… ':'')+orig.slice(start,end).trim()+(end<orig.length?' …':'')})
 }
 return hits
}
(async()=>{
 assert.equal(engine.searchFold('ابن تيمية'),engine.searchFold('بن تيمية'));
 assert.equal(engine.searchFold('السِّحر'),engine.searchFold('السحر'));
 let id=0;
 for(const [lang,queries] of Object.entries({
  ar:['النجمة السداسية','ابن تيمية','بن تيمية','zzzzzxxyy999'],
  en:['magic','ancient civilizations','zzzzzxxyy999'],
  de:['Wissenschaft','Koran','zzzzzxxyy999'],
  id:['sihir','Al Quran','zzzzzxxyy999']
 })){
  const file=path.join(root,'search-'+lang+'.json'),lines=JSON.parse(fs.readFileSync(file,'utf8'));
  const t0=performance.now(),index=await engine.buildSearchIndex(lines);
  const prep=performance.now()-t0;let previous;
  for(const query of queries){
   const raw=engine.searchFold(query),terms=raw.split(' ').filter(Boolean);
   const expected=reference(lines,raw,terms);
   const before=performance.now(),fallback=plain(await engine.scanSearchIndex(index,raw,terms));
   const fallbackMs=performance.now()-before;
   const request=++id,t1=performance.now();
   await mock.self.onmessage({data:{id:request,lang,raw,terms}});
   const response=mock.messages.find(m=>m.id===request);
   assert.ok(response&&!response.error);
   assert.deepEqual(plain(response.matches),expected);
   assert.deepEqual(fallback,expected);
   if(query==='بن تيمية')assert.deepEqual(expected,previous);
   previous=expected;
   console.log('SEARCH_MATCH',JSON.stringify({lang,query,hits:expected.length,bytes:fs.statSync(file).size,prep_ms:Math.round(prep),fallback_ms:Math.round(fallbackMs),worker_simulated_ms:Math.round(performance.now()-t1)}));
  }
  assert.equal(mock.requests.filter(x=>x==='/search-'+lang+'.json').length,1,'language index re-fetched');
 }
 const raw='magic',terms=['magic'],first=++id,second=++id;
 await Promise.all([mock.self.onmessage({data:{id:first,lang:'en',raw,terms}}),mock.self.onmessage({data:{id:second,lang:'en',raw:'zzzzzxxyy999',terms:['zzzzzxxyy999']}})]);
 assert.deepEqual(plain(mock.messages.find(m=>m.id===first).matches),[]);
 assert.deepEqual(plain(mock.messages.find(m=>m.id===second).matches),[]);
 await mock.self.onmessage({data:{id:++id,lang:'../../private',raw,terms}});
 assert.ok(mock.messages.at(-1).error);
 assert.equal(mock.requests.length,4);
 console.log('SEARCH_WORKER_INTEGRITY: four languages, exact reference parity, Arabic name alias, cache reuse, stale cancellation and invalid locale passed.');
})().catch(e=>{console.error(e);process.exit(1)});
