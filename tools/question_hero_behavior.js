'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.join(__dirname,'..'),code=fs.readFileSync(path.join(root,'a/question-hero.js'),'utf8');
const models={};
for(const lang of ['ar','en','de','id']){
 const html=fs.readFileSync(path.join(root,lang==='ar'?'':lang,'index.html'),'utf8');
 models[lang]=JSON.parse(html.match(/<script type="application\/json" id="question-hero-data">([\s\S]*?)<\/script>/)[1]);
}
const launch=Date.UTC(2026,11,25),stateKey='ahmedalhafiz.questionHero.v1',consentKey='ahmedalhafiz.analyticsConsent.v1';
class El{
 constructor(){this.textContent='';this.attrs={};this.dataset={};this.hidden=true;this.events={};this.rect={top:100,bottom:150,height:50};}
 getAttribute(k){return this.attrs[k]??null}
 setAttribute(k,v){this.attrs[k]=String(v)}
 addEventListener(k,f){(this.events[k]??=[]).push(f)}
 emit(k,e={}){for(const f of this.events[k]||[])f(e)}
 getBoundingClientRect(){return this.rect}
}
function boot(lang,{host='ahmedalhafiz.com',consent=null,state=null,blocked=false,day=launch}={}){
 const selectors=['[data-hero-category]','[data-hero-question]','[data-hero-link]','[data-hero-cta]','.painting','[data-hero-controls]','[data-hero-count]','[data-hero-prev]','[data-hero-next]'];
 const nodes=Object.fromEntries(selectors.map(s=>[s,new El()]));
 const link=nodes['[data-hero-link]'],doc=new El(),events=[],raf=[],winEvents={};
 let saved=state,observer;
 class Clock extends Date{static now(){return day}}
 class IO{constructor(cb){observer=cb}observe(){}}
 doc.createElement=tag=>{assert.equal(tag,'img');return new El()};
 nodes['.painting'].appendChild=image=>{
  assert.equal(image.attrs.fetchpriority,'high');
  assert.match(image.src,/^\/a\/\d+-s\.webp$/);
  assert(!nodes['.painting img']);
  nodes['.painting img']=image;
 };
 doc.documentElement={lang};doc.visibilityState='visible';
 doc.querySelector=s=>s==='[data-question-hero]'?{querySelector:k=>nodes[k]}:null;
 doc.getElementById=id=>id==='question-hero-data'?{textContent:JSON.stringify(models[lang])}:null;
 let storage={getItem:k=>{assert.equal(k,stateKey);if(blocked)throw Error('disabled');return saved},
              setItem:(k,v)=>{assert.equal(k,stateKey);if(blocked)throw Error('disabled');saved=v}};
 const win={gtag:(...args)=>events.push(args),IntersectionObserver:IO};
 vm.runInNewContext(code,{document:doc,window:win,location:{hostname:host},sessionStorage:storage,
  localStorage:{getItem:k=>{assert.equal(k,consentKey);if(blocked)throw Error('disabled');return consent}},
  Date:Clock,Intl,IntersectionObserver:IO,innerHeight:800,requestAnimationFrame:f=>raf.push(f),
  addEventListener:(k,f)=>{(winEvents[k]??=[]).push(f)}});
 const flush=()=>{while(raf.length)raf.shift()()};
 const observe=(visible=true)=>{observer([{isIntersecting:visible,intersectionRatio:visible?1:0}]);flush()};
 const assertQuestion=index=>{
  const q=models[lang].questions[index];
  assert.equal(link.dataset.questionId,q.id);assert.equal(link.getAttribute('href'),q.href);
  assert.equal(nodes['[data-hero-question]'].textContent,q.question);
  assert.equal(nodes['[data-hero-category]'].textContent,q.category);
  assert.equal(nodes['[data-hero-cta]'].textContent,q.cta);
  const picture=nodes['.painting img'];
  assert.equal(picture.alt,models[lang].artAlts[q.art]);
  assert.equal(picture.src,'/a/'+q.art+'-s.webp');
  assert.equal(picture.sizes,'(max-width:799px) 100vw, clamp(630px, 68vw, 796px)');
  assert.equal(picture.srcset,picture.src+' 600w, /a/'+q.art+'-hero.webp 800w, /a/'+q.art+'.webp 960w');
  assert.equal(nodes['[data-hero-controls]'].hidden,false);
 };
 return {nodes,link,events,doc,flush,observe,assertQuestion,state:()=>saved,
  next:()=>{nodes['[data-hero-next]'].emit('click');flush()},prev:()=>{nodes['[data-hero-prev]'].emit('click');flush()},
  consent:v=>{consent=v;doc.emit('click',{target:{closest:s=>s==='[data-consent="granted"]'&&v==='granted'}});flush()},
  crossTab:v=>{consent=v;for(const f of winEvents.storage||[])f({key:consentKey});flush()}};
}
let checked=0;
for(const lang of Object.keys(models)){
 const s=boot(lang);s.observe();
 for(let i=0;i<30;i++){s.assertQuestion(i);s.link.emit('click');s.next();checked++}
 s.assertQuestion(0);s.prev();s.assertQuestion(29);
 assert.equal(s.events.length,0,'no consent must never queue events');
 const returning=boot(lang,{state:s.state()});returning.assertQuestion(0);
 const nextDay=boot(lang,{day:launch+86400000});nextDay.assertQuestion(1);
 const switched=boot(lang,{state:JSON.stringify({day:Math.floor(launch/86400000),lang:lang==='ar'?'en':'ar',index:14})});switched.assertQuestion(14);
 const unavailable=boot(lang,{blocked:true});unavailable.assertQuestion(0);unavailable.next();unavailable.assertQuestion(1);unavailable.observe();unavailable.link.emit('click');assert.equal(unavailable.events.length,0);
 const granted=boot(lang,{consent:'granted'});granted.flush();assert.equal(granted.events.length,0,'no view before visibility');granted.observe();
 assert.equal(granted.events.length,1);assert.equal(granted.events[0][1],'homepage_question_view');
 granted.link.emit('click');assert.equal(granted.events.length,2);assert.equal(granted.events[1][1],'homepage_question_click');
 assert.deepEqual(Object.keys(granted.events[1][2]).sort(),['lang','question_id']);
 granted.next();assert.equal(granted.events.length,3);granted.prev();assert.equal(granted.events.length,3,'same view must not double count');
 granted.crossTab('denied');granted.link.emit('click');granted.next();assert.equal(granted.events.length,3,'revocation stops events');
 const accepting=boot(lang);accepting.observe();accepting.consent('granted');assert.equal(accepting.events.length,1);
 const local=boot(lang,{host:'localhost',consent:'granted'});local.observe();local.link.emit('click');assert.equal(local.events.length,0,'local preview must not send analytics');
 const invisible=boot(lang,{consent:'granted'});invisible.link.rect={top:900,bottom:950,height:50};invisible.observe();assert.equal(invisible.events.length,0,'offscreen must not count');
}
console.log('QUESTION_HERO_BEHAVIOR',JSON.stringify({localized_question_states:checked,locales:4,consent_checks:'passed',storage_fallback:'passed',daily_rotation:'passed',language_switch:'passed'}));
