'use strict';
const fold=s=>(s||'').toLocaleLowerCase().normalize('NFD').replace(/[\p{M}ـ]/gu,'').replace(/[أإآٱ]/g,'ا').replace(/[ىئ]/g,'ي').replace(/ؤ/g,'و').replace(/ة/g,'ه').replace(/[٠-٩]/g,n=>'٠١٢٣٤٥٦٧٨٩'.indexOf(n)).replace(/[^\p{L}\d]+/gu,' ').trim();

const searchFold=s=>fold(s).replace(/(^| )ابن(?= |$)/g,'$1بن');
const searchYield=()=>new Promise(resolve=>setTimeout(resolve,0));
async function buildSearchIndex(lines){
 const out=[];let deadline=performance.now()+12;
 for(const [p,entries] of Object.entries(lines)){
  const page=[];
  for(const [id,text] of entries){
   page.push([id,text,searchFold(text)]);
   if(performance.now()>deadline){await searchYield();deadline=performance.now()+12}
  }
  out.push([p,page])
 }
 return out
}
function searchSnippet(orig,norm,terms){
 const at=Math.max(0,norm.indexOf(terms[0])),ratio=orig.length/Math.max(1,norm.length);
 let start=Math.max(0,Math.floor(at*ratio)-42);
 if(start>0)start=Math.max(0,orig.lastIndexOf(' ',start)+1);
 let end=Math.min(orig.length,start+150);
 if(end<orig.length&&orig.lastIndexOf(' ',end)>start+75)end=orig.lastIndexOf(' ',end);
 return (start?'… ':'')+orig.slice(start,end).trim()+(end<orig.length?' …':'')
}
async function scanSearchIndex(all,raw,terms,current=()=>true){
 const matches=[];let deadline=performance.now()+12;
 for(const [p,lines] of all){
  if(!current())return [];
  let best,score=0;
  for(const line of lines){
   const norm=line[2],exact=norm.includes(raw),test=exact?30:terms.length>1&&terms.every(t=>norm.includes(t))?12:0;
   if(test>score){best=line;score=test;if(score===30)break}
  }
  if(best){const [loc,orig,norm]=best;matches.push({p,loc,score,snippet:searchSnippet(orig,norm,terms)})}
  if(performance.now()>deadline){await searchYield();deadline=performance.now()+12}
 }
 return current()?matches:[]
}

const indexes=new Map();
function indexText(lang){
 if(indexes.has(lang))return indexes.get(lang);
 const job=fetch('/search-'+lang+'.json',{cache:'default'}).then(r=>{if(!r.ok)throw Error('missing');return r.json()}).then(buildSearchIndex);
 indexes.set(lang,job);job.catch(()=>indexes.delete(lang));return job
}
let latest=0;
self.onmessage=async({data})=>{
 const {id,lang,raw,terms}=data||{};
 if(!Number.isSafeInteger(id)||!['ar','en','de','id'].includes(lang)||typeof raw!=='string'||!Array.isArray(terms)||!terms.every(t=>typeof t==='string')){
  self.postMessage({id,error:true});return
 }
 const serial=++latest,current=()=>serial===latest;
 try{
  const all=await indexText(lang);
  const matches=current()?await scanSearchIndex(all,raw,terms,current):[];
  self.postMessage({id,matches:current()?matches:[]})
 }catch{self.postMessage({id,error:true})}
};
