/* A question per visit, stable while reading; no autoplay or network lookup.
   Only non-identifying display state is kept in the current browser tab. */
(() => {
  'use strict';
  const root=document.querySelector('[data-question-hero]');
  const source=document.getElementById('question-hero-data');
  if(!root||!source)return;
  let model;
  try{model=JSON.parse(source.textContent)}catch(_){return}
  const questions=model.questions;
  const lang=document.documentElement.lang;
  const art=new Set([2, 5, 8, 11, 105, 108, 109, 110, 111, 112, 113, 115, 116, 117, 201, 203, 204]);
  const pathPattern=/^\/(?:en\/|de\/|id\/)?(?:articles|books)\/[a-z0-9-]+\/$/;
  if(model.lang!==lang||!Array.isArray(questions)||questions.length!==30||
     questions.some((q,i)=>q.id!=='q'+String(i+1).padStart(2,'0')||typeof q.question!=='string'||
       typeof q.category!=='string'||typeof q.cta!=='string'||!pathPattern.test(q.href)||!art.has(q.art)||typeof model.artAlts?.[q.art]!=='string'))return;
  const category=root.querySelector('[data-hero-category]');
  const question=root.querySelector('[data-hero-question]');
  const link=root.querySelector('[data-hero-link]');
  const cta=root.querySelector('[data-hero-cta]');
  // Keep the first question's illustration in noscript. Pick the actual
  // question before inserting an image so mobile clients fetch just one.
  const painting=root.querySelector('.painting');
  const image=document.createElement('img');
  image.width=600;
  image.height=480;
  image.setAttribute('fetchpriority','high');
  image.sizes='(max-width:799px) 100vw, 630px';
  const medium=new Set([2,5,8,11]);
  const controls=root.querySelector('[data-hero-controls]');
  const counter=root.querySelector('[data-hero-count]');
  const previous=root.querySelector('[data-hero-prev]');
  const next=root.querySelector('[data-hero-next]');
  if(!category||!question||!link||!cta||!painting||!controls||!counter||!previous||!next)return;

  const key='ahmedalhafiz.questionHero.v1';
  const day=Math.floor(Date.now()/86400000);
  const launch=Math.floor(Date.UTC(2026,11,25)/86400000);
  const daily=((day-launch)%questions.length+questions.length)%questions.length;
  let current=daily;
  try{
    const state=JSON.parse(sessionStorage.getItem(key)||'null');
    if(state&&state.day===day&&Number.isInteger(state.index)&&state.index>=0&&state.index<questions.length){
      current=state.lang===lang?(state.index+1)%questions.length:state.index;
    }
  }catch(_){}
  const fmt=new Intl.NumberFormat(lang,{minimumIntegerDigits:2,useGrouping:false});
  const plain=new Intl.NumberFormat(lang,{useGrouping:false});
  const consentKey='ahmedalhafiz.analyticsConsent.v1';
  const shown=new Set();
  let visible=false;

  function canMeasure(){
    try{
      return ['ahmedalhafiz.com','www.ahmedalhafiz.com'].includes(location.hostname)&&
        localStorage.getItem(consentKey)==='granted'&&typeof window.gtag==='function';
    }catch(_){return false}
  }
  function record(event){
    if(!canMeasure())return false;
    const q=questions[current];
    try{window.gtag('event',event,{question_id:q.id,lang});return true}
    catch(_){return false}
  }
  function impression(){
    if(!visible||document.visibilityState==='hidden')return;
    const r=link.getBoundingClientRect();
    const inView=Math.max(0,Math.min(innerHeight,r.bottom)-Math.max(0,r.top));
    if(r.height<=0||inView<r.height/2)return;
    const id=questions[current].id;
    if(!shown.has(id)&&record('homepage_question_view'))shown.add(id);
  }
  function paint(index){
    current=(index+questions.length)%questions.length;
    const q=questions[current];
    if(category.textContent!==q.category)category.textContent=q.category;
    if(question.textContent!==q.question)question.textContent=q.question;
    link.setAttribute('href',q.href);
    link.dataset.questionId=q.id;
    cta.textContent=q.cta;
    image.alt=model.artAlts[q.art];
    const src='/a/'+q.art+'-s.webp';
    if(image.getAttribute('src')!==src){
      const middle=medium.has(q.art)?', /a/'+q.art+'-hero.webp 800w':'';
      image.srcset=src+' 600w'+middle+', /a/'+q.art+'.webp 960w';
      image.src=src;
    }
    counter.textContent=fmt.format(current+1)+' / '+fmt.format(questions.length);
    counter.setAttribute('aria-label',model.countLabel.replace('{n}',plain.format(current+1)).replace('{total}',plain.format(questions.length)));
    try{sessionStorage.setItem(key,JSON.stringify({day,index:current,lang}))}catch(_){}
    requestAnimationFrame(impression);
  }
  previous.addEventListener('click',()=>paint(current-1));
  next.addEventListener('click',()=>paint(current+1));
  link.addEventListener('click',()=>{
    impression();
    record('homepage_question_click');
  });
  if('IntersectionObserver' in window){
    new IntersectionObserver(entries=>{
      visible=entries.some(e=>e.isIntersecting&&e.intersectionRatio>=.5);
      if(visible)impression();
    },{threshold:[0,.5,1]}).observe(link);
  }else{
    const check=()=>{
      const r=link.getBoundingClientRect();
      visible=r.height>0&&r.top>=0&&r.bottom<=innerHeight;
      impression();
    };
    addEventListener('scroll',check,{passive:true});
    addEventListener('resize',check,{passive:true});
    requestAnimationFrame(check);
  }
  // Existing analytics consent code owns the loader. Recheck only after
  // its consent handler has finished; rejection never queues an event.
  document.addEventListener('click',e=>{
    if(e.target.closest?.('[data-consent="granted"]'))requestAnimationFrame(impression);
  });
  addEventListener('storage',e=>{if(e.key===consentKey||e.key===null)requestAnimationFrame(impression)});
  document.addEventListener('visibilitychange',impression);
  controls.hidden=false;
  paint(current);
  painting.appendChild(image);
})();
