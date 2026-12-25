'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const key='ahmedalhafiz.analyticsConsent.v1',origin='https://ahmedalhafiz.com';
let count=0;
function equal(a,b){assert.deepEqual(a,b);count++}
function setup(file,lang){
 const nodes=[],handlers={},docHandlers={},storage=new Map([[key,'granted']]);
 function node(tag){return {tagName:tag,dataset:{},attrs:{},setAttribute(k,v){this.attrs[k]=v},addEventListener(){},remove(){this.removed=true},innerHTML:'',textContent:'',href:''}}
 const document={readyState:'complete',documentElement:{lang},cookie:'',
  createElement:node,querySelector(){return null},querySelectorAll(){return []},
  addEventListener(k,f){docHandlers[k]=f},
  getElementById(id){return nodes.find(n=>n.id===id&&!n.removed)||null},
  head:{appendChild(n){nodes.push(n)}},body:{appendChild(n){nodes.push(n)}}
 };
 const localStorage={getItem(k){return storage.get(k)||null},setItem(k,v){storage.set(k,String(v))},removeItem(k){storage.delete(k)}};
 const prefix=lang==='ar'?'':'/'+lang;
 const window={location:new URL(origin+prefix+'/articles/example/'),localStorage,addEventListener(k,f){handlers[k]=f}};
 vm.runInNewContext(fs.readFileSync(path.join(__dirname,'..','assets',file),'utf8'),{window,document,URL,Date,encodeURIComponent});
 function remote(value,k=key,area=localStorage){
  if(area===localStorage){if(k===null)storage.clear();else if(value===null)storage.delete(k);else storage.set(k,value)}
  handlers.storage({key:k,newValue:value,storageArea:area});
 }
 function click(){docHandlers.click({target:{closest(){return {href:origin+'/books/umm-abbas/',dataset:{},closest(){return null}}}}})}
 return {window,document,remote,click,localStorage,loads:()=>nodes.filter(n=>String(n.src||'').includes('googletagmanager.com')).length,
 events:()=>Array.from(window.dataLayer||[]).filter(e=>e[0]==='event').length,banner:()=>!!document.getElementById('analytics-consent')};
}
for(const [file,langs] of [['analytics-ga4-28.js',['ar','en','de']],['analytics-indonesia-pilot.js',['id']]]){
 for(const lang of langs){
  const e=setup(file,lang);
  equal(e.loads(),1);equal(e.banner(),false);e.click();equal(e.events(),1);
  e.remote('denied','unrelated');e.click();equal(e.events(),2);
  e.remote('denied',key,{});e.click();equal(e.events(),3);
  e.remote('denied');equal(e.window['ga-disable-G-TYFF6MTK0Y'],true);equal(e.banner(),false);e.click();equal(e.events(),3);
  e.remote(null);equal(e.banner(),true);e.click();equal(e.events(),3);
  e.remote('granted');equal(e.banner(),false);equal(e.loads(),1);equal(e.window['ga-disable-G-TYFF6MTK0Y'],false);e.click();equal(e.events(),4);
  e.remote(null,null);equal(e.banner(),true);equal(e.window['ga-disable-G-TYFF6MTK0Y'],true);e.click();equal(e.events(),4);
  e.remote('denied');equal(e.banner(),false);equal(e.loads(),1)
 }
}
console.log('CONSENT_TAB_SYNC '+JSON.stringify({assertions:count,languages:4,real_network_requests:0}));
