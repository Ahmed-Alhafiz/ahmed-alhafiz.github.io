#!/usr/bin/env python3
"""Real-browser responsive and interaction gate for the RC2 interface."""
from pathlib import Path
import json
import sys
import time
import traceback
from io import BytesIO
from PIL import Image, ImageDraw
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from v13_3_editorial_links import PAIRS as EDITORIAL_PAIRS

BASE = 'http://127.0.0.1:4173'
OUT = Path('visual-review/rc2-browser'); OUT.mkdir(parents=True, exist_ok=True)
opts = Options()
for flag in ('--headless=new','--no-sandbox','--disable-dev-shm-usage','--hide-scrollbars'):
    opts.add_argument(flag)
opts.set_capability('goog:loggingPrefs', {'browser':'ALL'})
opts.page_load_strategy = 'eager'
driver = webdriver.Chrome(options=opts)
wait = WebDriverWait(driver, 10)
driver.set_page_load_timeout(25)
driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument',{'source':"window.__documentPolicyViolations=[];addEventListener('securitypolicyviolation',e=>window.__documentPolicyViolations.push({directive:e.violatedDirective,blocked:e.blockedURI}));"})
results=[]
CONTACTS={"https://www.instagram.com/ahmed_666_8","mailto:hhafz9924@gmail.com"}
THUMBNAILS={}

def find(sel): return driver.find_element(By.CSS_SELECTOR, sel)
def all_(sel): return driver.find_elements(By.CSS_SELECTOR, sel)
def js(code,*args): return driver.execute_script(code,*args)
def viewport(w,h):
    driver.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width':w,'height':h,'deviceScaleFactor':1,'mobile':False})
def click(el):
    js('arguments[0].scrollIntoView({block:"center",inline:"nearest",behavior:"instant"})',el)
    el.click()
def show(name, trigger=None):
    el=find(trigger or f'button[data-open="{name}"]');click(el)
    wait.until(lambda _: js('return document.getElementById(arguments[0]).open',name))
    return el

def open_page(route):
    driver.get(BASE+route)
    wait.until(lambda _: js('return document.readyState') in ('interactive','complete'))
    js("document.documentElement.style.setProperty('scroll-behavior','auto','important')")
    # Reject actual consent UI, never accept or contact analytics services.
    reject=all_('#analytics-consent button[data-consent=denied]')
    if reject:
        click(reject[0]);wait.until(lambda _:not all_('#analytics-consent'))
    assert not all_('script[src*="googletagmanager"]'), 'Analytics loaded without consent'
    assert js("return !!document.querySelector('meta[http-equiv=Content-Security-Policy]')"),route

def case(name,fn):
    try:
        fn()
        violations=js('return window.__documentPolicyViolations||[]')
        assert not violations,('unexpected CSP violation',violations[:4])
        results.append({'name':name,'pass':True})
    except Exception as exc:
        results.append({'name':name,'pass':False,'error':str(exc)[:1200]})
        print('RC2_BROWSER_FAIL',name,str(exc)[:300],flush=True)
        traceback.print_exc()
        failures=sum(not r['pass'] for r in results)
        if failures<=15:
            try: driver.save_screenshot(str(OUT/f'failure-{failures:02}.png'))
            except Exception: pass
    if len(results)%50==0:print('RC2_BROWSER_PROGRESS',len(results),flush=True)

def footer_geometry(route):
    wait.until(lambda _:len(all_('footer .footer-channels a'))==2)
    footer=find('footer#site-footer'); links=all_('footer .footer-channels a')
    assert {e.get_attribute('href') for e in links}==CONTACTS,route
    lang=js('return document.documentElement.lang'); root='/' if lang=='ar' else '/'+lang+'/'
    assert urlsplit(find('footer .footer-identity').get_attribute('href')).path==root,route
    assert js("return [...document.querySelectorAll('footer .footer-channels a,footer .footer-identity')].every(e=>{const r=e.getBoundingClientRect();return e.textContent.trim()&&r.width>=43&&r.height>=43&&r.left>=-1&&r.right<=innerWidth+1})"),route
    assert not all_('footer [data-open=languages],footer [hreflang]'),route

def loaded_images(selector):
    js("document.querySelectorAll(arguments[0]).forEach(i=>i.loading='eager')",selector)
    wait.until(lambda _: js("return [...document.querySelectorAll(arguments[0])].every(i=>i.complete&&i.naturalWidth>0)",selector))

def image_geometry(selector):
    loaded_images(selector)
    bad=js("""return [...document.querySelectorAll(arguments[0])].flatMap(i=>{const r=i.getBoundingClientRect(),s=getComputedStyle(i);if(!r.width||!r.height)return [];const ratio=i.naturalWidth/i.naturalHeight;const avatar=i.matches('header .portrait.small')&&s.objectFit==='cover'&&Math.abs(r.width-r.height)<=1&&i.getAttribute('src')==='/assets/portraits/ahmed-alhafiz-348.webp';return (r.left < -1 || r.right > innerWidth+1 || (!avatar&&s.objectFit!=='contain'&&Math.abs((r.width/r.height)/ratio-1)>.04))?[{src:i.currentSrc,w:r.width,h:r.height,fit:s.objectFit}]:[]})""",selector)
    assert not bad,bad

def snapshot(name):
    js('scrollTo(0,0)');js('return document.fonts.ready')
    im=Image.open(BytesIO(driver.get_screenshot_as_png())).convert('RGB')
    assert im.getextrema()!=((0,0),(0,0),(0,0)),name
    im.thumbnail((260,340));THUMBNAILS.setdefault(str(js('return innerWidth')),[]).append((name,im.copy()))

def geometry(route):
    open_page(route)
    assert not all_('[data-open=passage],dialog#passage'),route
    footer_geometry(route)
    info=js('''const h=document.querySelector('header.mast'),ids=[...document.querySelectorAll('[id]')].map(e=>e.id);
      const nav=h?.querySelector('nav');
      const links=[...document.querySelectorAll('#languages a[hreflang]')].map(a=>[a.hreflang,new URL(a.href).pathname]);
      const alts=[...document.querySelectorAll('link[rel=alternate][hreflang]')].filter(a=>a.hreflang!=='x-default'&&a.hreflang!==document.documentElement.lang).map(a=>[a.hreflang,new URL(a.href).pathname]);
      return {width:innerWidth,scroll:document.documentElement.scrollWidth,header:!!h,nav:nav?.querySelectorAll('a').length||0,footer:!!document.querySelector('footer#site-footer'),h1:document.querySelectorAll('h1').length,dupes:ids.filter((x,i)=>ids.indexOf(x)!==i),langs:links,alts,
       controls:[...h.querySelectorAll('button')].map(e=>({label:e.getAttribute('aria-label')||e.innerText,visible:e.getBoundingClientRect().width>0}))};''')
    assert info['header'] and info['nav']==4 and info['footer'] and info['h1']==1,info
    assert info['scroll']<=info['width']+1 and not info['dupes'],info
    assert all(x['label'] for x in info['controls']),info
    assert js("return [...document.querySelectorAll('header.mast nav a,header.mast button')].every(e=>{const r=e.getBoundingClientRect();return !r.width||!r.height||(r.left>=-1&&r.right<=innerWidth+1&&r.height>=43)})"),route
    actual=dict(info['langs'])
    assert all(actual.get(k)==v for k,v in info['alts']),info
    if all_('main.reader'):
        assert js("""return [...document.querySelectorAll('main .closing > a.cta')].every(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return !r.width||!r.height||(r.width>=44&&r.height>=44&&r.left>=-1&&r.right<=innerWidth+1&&parseFloat(s.borderRadius)>=7)})"""),route
        show('contents','main .readbar [data-open=contents]')
        dims=js('''const d=document.querySelector('#contents');const b=d.getBoundingClientRect();const links=[...d.querySelectorAll('a.jump')];return {n:links.length,width:d.clientWidth,scroll:d.scrollWidth,outside:links.filter(a=>{const r=a.getBoundingClientRect();return r.left<b.left-1||r.right>b.right+1}).length,missing:links.filter(a=>{try{return !document.getElementById(decodeURIComponent(a.hash.slice(1)))}catch{return true}}).map(a=>a.hash)}''')
        assert dims['n']>0 and dims['scroll']<=dims['width']+1 and not dims['outside'] and not dims['missing'],(route,dims)
        last=all_('#contents a.jump')[-1];target=unquote(urlsplit(last.get_attribute('href')).fragment)
        click(last)
        wait.until(lambda _:not js('return document.querySelector("#contents").open'))
        assert unquote(urlsplit(driver.current_url).fragment)==target,(route,target,driver.current_url)
        assert js('return document.activeElement===document.getElementById(arguments[0])',target),(route,'focus drift',target)
    errors=[x for x in driver.get_log('browser') if x['level']=='SEVERE' and x.get('source')=='javascript']
    assert not errors,errors[:5]

def language_and_menu(route):
    open_page(route)
    menu=show('menu','header [data-open=menu]')
    assert len(all_('#menu nav a'))==4
    driver.switch_to.active_element.send_keys(Keys.ESCAPE)
    wait.until(lambda _:not js('return document.querySelector("#menu").open'))
    assert js('return document.activeElement===arguments[0]',menu)
    trigger=show('languages','header [data-open=languages]')
    options=all_('#languages a[hreflang]');assert len(options)==3
    link=options[0];lang=link.get_attribute('hreflang');target=urlsplit(link.get_attribute('href')).path
    # Rewrite only the origin of absolute links to the local CI fixture.
    js('arguments[0].href=new URL(arguments[0].href).pathname',link)
    click(link)
    wait.until(lambda _:js('return document.documentElement.lang')==lang)
    assert urlsplit(driver.current_url).path==target

def catalogue(route):
    open_page(route)
    field=find('#filters input[name=q]');counter=find('#library-results')
    total=int(counter.get_attribute('data-total'));assert total==len(all_('.items a.entry'))
    field.send_keys('zzzxxyy-no-match-999')
    wait.until(lambda _: (find('[data-empty]').is_displayed() and not all_('.flatlist a.entry')))
    click(find('[data-reset]'))
    wait.until(lambda _:not find('[data-empty]').is_displayed())
    assert field.get_attribute('value')=='' and js('return document.activeElement===arguments[0]',field)
    assert len([e for e in all_('.items a.entry') if e.get_attribute('href')])==total
    # Every linked catalogue item must remain present with JavaScript disabled.
    driver.execute_cdp_cmd('Emulation.setScriptExecutionDisabled',{'value':True})
    try:
        driver.get(BASE+route+'?no_script_rc2=1')
        assert len(all_('.items a.entry'))==total
    finally:driver.execute_cdp_cmd('Emulation.setScriptExecutionDisabled',{'value':False})

def cover(route):
    open_page(route);footer_geometry(route);image_geometry('main button.displayCover img')
    assert not all_('main button.displayCover .zoom-hint'),route
    trigger=find('main button.displayCover');img=find('main button.displayCover img')
    assert js("""const b=arguments[0],i=arguments[1],r=b.getBoundingClientRect(),s=i.getBoundingClientRect();return b.textContent.trim()===''&&b.getAttribute('aria-label')&&Math.abs(r.width-s.width)<=2&&Math.abs(r.height-s.height)<=2&&getComputedStyle(b).cursor==='zoom-in'""",trigger,img),route
    click(img)
    wait.until(lambda _:js('return document.getElementById("fullcover").open'))
    wait.until(lambda _:js('return document.querySelector("#fullcover img").naturalWidth>0'))
    image_geometry('#fullcover img')
    assert js("return document.querySelector('#fullcover img').getBoundingClientRect().width>0")
    driver.switch_to.active_element.send_keys(Keys.ESCAPE)
    wait.until(lambda _:not js('return document.querySelector("#fullcover").open'))
    trigger.send_keys(Keys.ENTER)
    wait.until(lambda _:js('return document.getElementById("fullcover").open'))
    click(find('#fullcover [data-close]'))
    wait.until(lambda _:not js('return document.getElementById("fullcover").open'))
    if 'sirou-fi-alard' in route:
        links=all_('main a[href^="https://house101.ae/product/"]')
        assert len(links)==2 and len({e.get_attribute('href') for e in links})==1
        assert all_('#ordering a[href^="mailto:info@house101.ae"]') and all_('#ordering a[href^="tel:+971555023671"]')

def visual_page(route):
    open_page(route);footer_geometry(route)
    js('return document.fonts.ready')
    image_geometry('img.portrait,main img.original-cover:not(.full)')
    assert js('return document.documentElement.scrollWidth<=innerWidth+1'),route
    assert js("return [...document.querySelectorAll('main h1,main h2,main .contact-channel')].every(e=>{const r=e.getBoundingClientRect();return !r.width||!r.height||(r.left>=-1&&r.right<=innerWidth+1)})"),route
    if all_('main.author'):
        contacts=all_('main #contact a.contact-channel');assert {x.get_attribute('href') for x in contacts}==CONTACTS
    snapshot(route)

def reviewed_reader(route):
    open_page(route);footer_geometry(route)
    js('return document.fonts.ready');loaded_images('main img')
    info=js("""const b=document.querySelector('main .prosebody'),h=document.querySelector('h1');const r=h.getBoundingClientRect();const style=getComputedStyle(b);return {h1:document.querySelectorAll('h1').length,dir:style.direction,body:b.innerText.length,scroll:document.documentElement.scrollWidth,width:innerWidth,heading:r.width,left:r.left,right:r.right,fontSize:parseFloat(style.fontSize),lineHeight:parseFloat(style.lineHeight),bad:[...b.querySelectorAll('h2,h3,img')].map(e=>({left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right,width:e.getBoundingClientRect().width})).filter(r=>r.width&&(r.left < -1 || r.right > innerWidth+1))}""")
    assert info['h1']==1 and info['dir']=='ltr' and info['body']>1500 and info['scroll']<=info['width']+1 and info['left']>=-1 and info['right']<=info['width']+1 and info['fontSize']>=16 and info['lineHeight']>=1.4*info['fontSize'] and not info['bad'],(route,info)
    # Wide comparison tables must remain fully reachable within a bounded,
    # keyboard-focusable scroll container, not overflow the page or be clipped.
    tables=js("""return [...document.querySelectorAll('main .prosebody table')].flatMap(t=>{
      const tr=t.getBoundingClientRect();if(!tr.width)return [];
      const box=t.closest('.scrollbox');if(!box)return [{reason:'missing scroll container'}];
      const r=box.getBoundingClientRect(),style=getComputedStyle(box),max=box.scrollWidth-box.clientWidth;
      if(r.left < -1||r.right>innerWidth+1||box.tabIndex!==0||!['auto','scroll'].includes(style.overflowX)||box.scrollWidth+2<tr.width)return [{reason:'inaccessible table',width:r.width,content:tr.width}];
      if(max>1){const before=box.scrollLeft;box.scrollLeft=style.direction==='rtl'?-max:max;const end=box.scrollLeft;box.scrollLeft=before;if(Math.abs(end)+2<max)return [{reason:'unreachable last column',max,end}]}
      return [];
    })""")
    assert not tables,(route,tables)
    snapshot(route)

def contact_fallback(route):
    driver.execute_cdp_cmd('Emulation.setScriptExecutionDisabled',{'value':True})
    try:
        driver.get(BASE+route+'?no_script_rc2=1')
        expected=urlsplit(find('footer a[href$="/about/"]').get_attribute('href')).path
        driver.get(BASE+expected)
        assert {e.get_attribute('href') for e in all_('main #contact a.contact-channel')}==CONTACTS
    finally:driver.execute_cdp_cmd('Emulation.setScriptExecutionDisabled',{'value':False})


def compact_portrait(route):
    open_page(route)
    loaded_images('header img.portrait.small')
    info=js("""const i=document.querySelector('header img.portrait.small'),r=i.getBoundingClientRect();
      const p=performance.getEntriesByType('resource').filter(e=>new URL(e.name).pathname===new URL(i.currentSrc).pathname);
      return {src:new URL(i.currentSrc).pathname,natural:[i.naturalWidth,i.naturalHeight],size:[r.width,r.height],left:r.left,right:r.right,viewport:innerWidth,original:performance.getEntriesByType('resource').some(e=>new URL(e.name).pathname==='/ahmed-alhafiz-author.png'),resources:p.map(e=>({encoded:e.encodedBodySize,transfer:e.transferSize}))};""")
    assert info['src']=='/assets/portraits/ahmed-alhafiz-348.webp' and info['natural']==[348,435],info
    assert 20<=info['size'][0]<=48 and abs(info['size'][0]-info['size'][1])<=1 and info['left']>=-1 and info['right']<=info['viewport']+1,info
    assert not info['original'],info
    print('V13_1_PORTRAIT',route,json.dumps(info),flush=True)

def related_navigation(source,target,lang):
    open_page(source)
    entry=find(f'main a.entry[href="{target}"]')
    js('arguments[0].scrollIntoView({block:"center",behavior:"instant"})',entry)
    assert js('''const e=arguments[0],r=e.getBoundingClientRect();return r.width>0&&r.left>=-1&&r.right<=innerWidth+1&&e.textContent.trim().length>0''',entry)
    entry.send_keys(Keys.ENTER)
    wait.until(lambda _:urlsplit(driver.current_url).path==target)
    assert js('return document.documentElement.lang')==lang
    assert js('return document.querySelector("link[rel=canonical]").href')=='https://ahmedalhafiz.com'+target

def english_anchor(source,target,label):
    open_page(source)
    entry=find(f'main a[href="{target}"][lang="en"][hreflang="en"]')
    assert entry.text.strip()==label
    js('arguments[0].scrollIntoView({block:"center",behavior:"instant"})',entry)
    entry.send_keys(Keys.ENTER)
    wait.until(lambda _:urlsplit(driver.current_url).path==target)
    assert js('return document.documentElement.lang')=='en'


def home_question_portal(route):
    open_page(route)
    assert not all_('main [data-open="passage"]') and not all_('dialog#passage') and not all_('.opening .prologue blockquote'),route
    root=find('[data-question-hero]')
    assert root.is_displayed()
    model=js("return JSON.parse(document.getElementById('question-hero-data').textContent)")
    qs=model['questions'];assert len(qs)==30
    a=find('[data-hero-link]');nxt=find('[data-hero-next]');prev=find('[data-hero-prev]')
    first=a.get_attribute('data-question-id')
    start=next(i for i,q in enumerate(qs) if q['id']==first)
    seen=set();heights=[]
    for offset in range(30):
        q=qs[(start+offset)%30]
        wait.until(lambda _:a.get_attribute('data-question-id')==q['id'])
        assert a.get_attribute('href')==BASE+q['href'],(route,q['id'],'destination')
        assert find('[data-hero-question]').text==q['question'],(route,q['id'],'question')
        assert find('[data-hero-category]').text==q['category'] and find('[data-hero-cta]').text==q['cta'],(route,q['id'],'labels')
        assert js("return document.querySelector('[data-hero-count]').getAttribute('aria-label').length>0")
        art=q['art']
        assert find('.question-hero img').get_attribute('alt')==model['artAlts'][str(art)],(route,q['id'],'art description')
        allowed=[f'/a/{art}-s.webp', f'/a/{art}.webp']
        if art in (2,5,8,11):
            allowed.append(f'/a/{art}-hero.webp')
        wait.until(lambda _:js("const e=document.querySelector('.question-hero img');return e.complete&&e.naturalWidth>0&&arguments[0].includes(new URL(e.currentSrc).pathname)",allowed))
        assert js("""const r=document.querySelector('.question-hero'),q=r.querySelector('.hero-teaser').getBoundingClientRect(),a=r.querySelector('[data-hero-link]').getBoundingClientRect(),p=r.querySelector('[data-hero-controls]').getBoundingClientRect();
          return document.documentElement.scrollWidth<=innerWidth+1&&q.width>0&&q.height>0&&q.bottom<=a.top+1&&a.bottom<=p.top+1&&
            [...r.querySelectorAll('button,a[href]')].every(e=>{const b=e.getBoundingClientRect();return b.width>=44&&b.height>=43&&b.left>=-1&&b.right<=innerWidth+1})&&parseFloat(getComputedStyle(r.querySelector('[data-hero-link]')).borderRadius)>=7"""),(route,q['id'],'hero geometry')
        heights.append(js("return document.querySelector('.question-hero').getBoundingClientRect().height"))
        seen.add(q['id'])
        if q['id'] in ('q01','q02','q05','q10') and js('return innerWidth') in (390,1440):
            js('scrollTo(0,0)');js('return document.fonts.ready')
            driver.save_screenshot(str(OUT/f"question-portal-{model['lang']}-{js('return innerWidth')}-{q['id']}.png"))
        click(nxt)
    assert len(seen)==30 and a.get_attribute('data-question-id')==first,(route,'cycle/wrap')
    click(prev);assert a.get_attribute('data-question-id')==qs[(start-1)%30]['id']
    click(nxt);assert a.get_attribute('data-question-id')==first
    expected=qs[start]['href']
    print('QUESTION_HERO_BROWSER',json.dumps({'route':route,'viewport':js('return innerWidth'),'states':len(seen),'min_height':min(heights),'max_height':max(heights)}),flush=True)
    assert not all_('script[src*="googletagmanager"]')
    click(a)
    wait.until(lambda _:urlsplit(driver.current_url).path==expected)
    assert all_('main.reader,main.book'),(route,expected)

def question_no_js(route):
    driver.execute_cdp_cmd('Emulation.setScriptExecutionDisabled',{'value':True})
    try:
        driver.get(BASE+route+'?no_script_question_portal=1')
        hero=find('[data-question-hero]')
        link=find('[data-hero-link]')
        assert hero.is_displayed() and link.is_displayed()
        assert link.get_attribute('data-question-id')=='q01'
        assert not find('[data-hero-controls]').is_displayed()
        expected=(route if route!='/id/' else '/id/')+'articles/'+('sebelum-big-bang/' if route=='/id/' else 'before-big-bang-science-limits/')
        assert urlsplit(link.get_attribute('href')).path==expected
        link.click()
        wait.until(lambda _:urlsplit(driver.current_url).path==expected)
        assert all_('main.reader')
    finally:driver.execute_cdp_cmd('Emulation.setScriptExecutionDisabled',{'value':False})

def book_synopsis(route):
    open_page(route)
    lead=find('#about-book > p')
    summary=find('#about-book > details.extended > summary')
    assert lead.is_displayed() and len(lead.text)>100,route
    assert not js('return arguments[0].parentElement.open',summary),route
    click(summary)
    wait.until(lambda _:js('return arguments[0].parentElement.open',summary))
    assert js('''const p=[...document.querySelectorAll('#about-book > details.extended:first-of-type > p')];
      return p.length>=3&&p.every(e=>{const r=e.getBoundingClientRect();return e.innerText.trim().length>0&&r.width>0&&r.height>0&&r.left>=-1&&r.right<=innerWidth+1})&&document.documentElement.scrollWidth<=innerWidth+1'''),route
    click(summary)
    wait.until(lambda _:not js('return arguments[0].parentElement.open',summary))
    assert not all_('main [data-open="passage"]') and not all_('dialog#passage') and not all_('.bookinfo figure'),route
    links=all_('main .bookacts a[href]')
    assert links,route
    assert js("""return [...document.querySelectorAll('main .bookacts a')].every(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>=44&&r.height>=44&&r.left>=-1&&r.right<=innerWidth+1&&parseFloat(s.borderRadius)>=7})"""),route
    if route=='/books/umm-abbas/' and js('return innerWidth') in (390,1440):
        js('arguments[0].scrollIntoView({block:"center",behavior:"instant"})',links[0])
        js('return document.fonts.ready')
        driver.save_screenshot(str(OUT/f'v13-2-book-actions-{js("return innerWidth")}.png'))
    action=next(e for e in links if urlsplit(e.get_attribute('href')).fragment in ('ordering','research'))
    fragment=urlsplit(action.get_attribute('href')).fragment
    click(action)
    wait.until(lambda _:urlsplit(driver.current_url).fragment==fragment)
    assert js('return !!document.getElementById(arguments[0])',fragment),route


def lookup_search(route,lang):
    open_page(route)
    # Derive a unique exact phrase from the real index; do not fetch the index
    # in the page before the cold query. Search remains an article-only surface.
    corpus=json.loads(Path(f'search-{lang}.json').read_text(encoding='utf-8'))
    pool=[(p,loc,text) for p,items in corpus.items() for loc,text in items if len(text.split())>=14 and loc]
    selected=[]
    for p,loc,text in pool:
        phrase=' '.join(text.split()[4:12])
        if len(phrase)<20 or len(phrase)>130 or sum(phrase in t for _,_,t in pool)!=1:continue
        selected.append((p,loc,phrase))
        if len(selected)==2:break
    assert len(selected)==2,(lang,'missing unique test phrase')
    show('lookup','header [data-open=lookup]')
    field=find('#find-all')
    quick=WebDriverWait(driver,10,poll_frequency=.05)
    for phase,(p,loc,phrase) in zip(('cold','warm'),selected):
        t=time.monotonic()
        js("""const e=arguments[0];e.value=arguments[1];e.dispatchEvent(new Event('input',{bubbles:true}));""",field,phrase)
        quick.until(lambda _:js("""return [...document.querySelectorAll('#lookup-hits a.hit')].some(a=>new URL(a.href).pathname===arguments[0]&&a.querySelector('.snippet'))""",p),message='missing body phrase '+lang+' '+phase)
        ms=round((time.monotonic()-t)*1000)
        print('V13_3_BROWSER_SEARCH',json.dumps({'lang':lang,'phase':phase,'duration_ms':ms,'expected':p,'viewport':js('return innerWidth'),'results':len(all_('#lookup-hits a.hit'))}),flush=True)
    js("""const e=arguments[0];for(const q of [arguments[1],'zzzzzxxyy999-no-match']){e.value=q;e.dispatchEvent(new Event('input',{bubbles:true}))}""",field,selected[0][2])
    quick.until(lambda _:bool(all_('#lookup-hits .no-hits')),message='stale or missing empty results '+lang)
    assert not all_('#lookup-hits a.hit'),lang
    field.send_keys(Keys.ESCAPE)
    quick.until(lambda _:not js('return document.getElementById("lookup").open'),message='Escape did not close lookup '+lang)
    errors=[x for x in driver.get_log('browser') if x['level']=='SEVERE' and x.get('source')=='javascript']
    assert not errors,errors[:5]


def mobile_home_assets(route):
    driver.execute_cdp_cmd('Network.clearBrowserCache',{})
    open_page(route)
    assert len(all_('main img.original-cover.grid[loading=lazy]'))==4,route
    hero=find('.opening img')
    assert hero.get_attribute('fetchpriority')=='high' and hero.get_attribute('loading')!='lazy',route
    thumbs=all_('main img.thumb')
    assert len(thumbs)==8 and all(x.get_attribute('srcset') and x.get_attribute('sizes') for x in thumbs)
    loaded_images('main img.thumb')
    paths=js("return [...new Set([...document.querySelectorAll('main img.thumb')].map(e=>new URL(e.currentSrc).pathname))]")
    assert paths and all('/a/thumbs/' in p for p in paths),(route,paths)
    selected=sum(Path(p.lstrip('/')).stat().st_size for p in paths)
    original=sum(Path('a/'+Path(p).name.split('-')[0]+'.webp').stat().st_size for p in paths)
    assert selected<original
    print('V13_3_MOBILE_IMAGES',json.dumps({'route':route,'viewport':js('return innerWidth'),'unique_images':len(paths),'selected_bytes':selected,'original_bytes':original}),flush=True)

def fallback_lookup():
    token=driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument',{'source':'window.Worker=undefined;'})['identifier']
    try:lookup_search('/','ar')
    finally:driver.execute_cdp_cmd('Page.removeScriptToEvaluateOnNewDocument',{'identifier':token})

def privacy(route):
    open_page(route);click(find('[data-analytics-consent-reset]'))
    wait.until(lambda _:bool(all_('#analytics-consent')))
    assert not all_('script[src*="googletagmanager"]')
    click(find('#analytics-consent button[data-consent=denied]'))
    wait.until(lambda _:not all_('#analytics-consent'))


def policy_probe(route):
    open_page(route)
    assert js("""return document.querySelector('meta[http-equiv=Content-Security-Policy]').content.includes("object-src 'none'")""")
    js("""window.__inlineProbe=false;window.__dataProbe=false;
          let a=document.createElement('script');a.textContent='window.__inlineProbe=true';document.head.append(a);
          let b=document.createElement('script');b.src='data:text/javascript,window.__dataProbe=true';document.head.append(b);""")
    wait.until(lambda _:js('return window.__documentPolicyViolations.length>=2'))
    assert js('return window.__inlineProbe===false && window.__dataProbe===false'),route
    violations=js('return window.__documentPolicyViolations')
    assert all(v['directive'].startswith('script-src') for v in violations),violations
    js('window.__documentPolicyViolations=[]')
    print('CSP_BROWSER_BLOCK',route,json.dumps(violations),flush=True)

def consent_tabs(route):
    open_page(route)
    original=driver.current_window_handle
    try:
        driver.switch_to.new_window('tab')
        second=driver.current_window_handle
        open_page(route)
        click(find('[data-analytics-consent-reset]'))
        wait.until(lambda _:bool(all_('#analytics-consent')))
        driver.switch_to.window(original)
        wait.until(lambda _:bool(all_('#analytics-consent')))
        click(find('#analytics-consent button[data-consent=denied]'))
        wait.until(lambda _:not all_('#analytics-consent'))
        driver.switch_to.window(second)
        wait.until(lambda _:not all_('#analytics-consent'))
        assert not all_('script[src*="googletagmanager"]')
        assert not js('return window.__documentPolicyViolations||[]')
    finally:
        if driver.current_window_handle!=original:driver.close()
        else:
            for h in driver.window_handles:
                if h!=original:driver.switch_to.window(h);driver.close()
        driver.switch_to.window(original)
    assert not all_('script[src*="googletagmanager"]')
    print('CONSENT_BROWSER_TABS',route,'passed',flush=True)

try:
    routes=[urlsplit(e.text).path for e in ET.parse('sitemap.xml').findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
    viewport(360,800)
    for route in routes:case('360px '+route,lambda route=route:geometry(route))
    for w,h in ((320,800),(390,844),(390,430),(1440,1000)):
        viewport(w,h)
        for prefix in ('','/en','/de','/id'):
            case(f'{w}x{h} menu/language {prefix}/',lambda prefix=prefix:language_and_menu(prefix+'/'))
        for route in ('/articles/ratq-fatq-big-bang/','/en/articles/sleep-paralysis-jathoom/','/de/articles/umm-abbas-family-fear/','/id/articles/ketindihan-melihat-sosok/','/articles/dabbat-al-ard/','/articles/isa-alayhi-al-salam-descent/','/articles/ibn-al-athir-al-kamil-history/','/articles/hulagu-khan-history/','/articles/sayf-al-din-qutuz-history/','/articles/khwarazmian-empire-history/','/articles/sun-rising-from-west/','/articles/smoke-sign-of-the-hour/'):
            case(f'{w}x{h} reader {route}',lambda route=route:geometry(route))
    viewport(390,844)
    for prefix in ('','/en','/de','/id'):
        case('catalogue '+prefix,lambda prefix=prefix:catalogue(prefix+'/articles/'))
        case('privacy '+prefix,lambda prefix=prefix:privacy(prefix+'/privacy/'))
    for prefix in ('','/en','/de'):
        for slug in ('sirou-fi-alard','umm-abbas','kitab-al-kutub','juhayman'):
            route=f'{prefix}/books/{slug}/';case('cover '+route,lambda route=route:cover(route))
    # Retain exhaustive reviewed Indonesian rendering at narrow/mobile/desktop
    # sizes, and visually inspect priority author/book pages at mobile/desktop.
    readers=[r for r in routes if r.startswith(('/id/articles/','/id/guides/')) and r!='/id/articles/']
    assert len(readers)==59,readers
    for w,h in ((360,800),(768,1000),(1440,1000)):
        viewport(w,h)
        for route in readers:case(f'{w}px translation rendering {route}',lambda route=route:reviewed_reader(route))
    for w,h in ((390,844),(1440,1000)):
        viewport(w,h)
        for prefix in ('','/en','/de','/id'):
            for tail in ('/','/about/'):
                route=prefix+tail;case(f'{w}px author visual {route}',lambda route=route:visual_page(route))
            if prefix!='/id':
                route=prefix+'/books/';case(f'{w}px book catalogue visual {route}',lambda route=route:visual_page(route))
                if w==1440:
                    for slug in ('sirou-fi-alard','umm-abbas','kitab-al-kutub','juhayman'):
                        route=prefix+'/books/'+slug+'/';case(f'{w}px original cover {route}',lambda route=route:cover(route))
    for prefix in ('','/en','/de','/id'):
        case('no-JS contact '+prefix,lambda prefix=prefix:contact_fallback(prefix+'/'))

    for w,h in ((320,800),(390,844),(1440,1000)):
        viewport(w,h)
        for prefix in ('','/en','/de','/id'):
            route=prefix+'/'
            case(f'{w}px compact header {route}',lambda route=route:compact_portrait(route))
    viewport(320,800)
    for source,target,lang in (
        ('/articles/sun-rising-from-west/','/articles/dabbat-al-ard/','ar'),
        ('/articles/smoke-sign-of-the-hour/','/articles/sun-rising-from-west/','ar'),
        ('/articles/dabbat-al-ard/','/articles/isa-alayhi-al-salam-descent/','ar'),
        ('/articles/isa-alayhi-al-salam-descent/','/articles/dabbat-al-ard/','ar'),
        ('/articles/bayah-in-islam/','/articles/wala-bara-in-islam/','ar'),
        ('/articles/quran-science-method-evidence/','/articles/how-concepts-form-adam-names-scientific-models/','ar'),
        ('/de/articles/quran-science-method-evidence/','/de/articles/how-concepts-form-adam-names-scientific-models/','de'),
        ('/en/articles/magic-with-personal-photo/','/en/articles/shams-al-maarif-truth-reading-ruling/','en'),
        ('/en/articles/fear-physical-symptoms-umm-abbas/','/en/guides/arabic-psychological-horror/','en'),
        ('/id/articles/mukjizat-ilmiah-al-quran-bukti-dan-tafsir/','/id/articles/bagaimana-konsep-terbentuk/','id'),
        ('/id/articles/gejala-fisik-karena-takut/','/id/guides/horor-psikologis-novel-arab/','id'),
    ):
        case('320px related '+source,lambda source=source,target=target,lang=lang:related_navigation(source,target,lang))
    for source,target,label in (
        ('/en/articles/marib-dam-sayl-al-arim/','/en/articles/civilization-knowledge-justice-collapse/','why civilizations collapse'),
        ('/en/articles/quran-day-thousand-fifty-thousand-years-relativity/','/en/articles/six-days-creation-cosmic-time/','A separate article on the six days'),
    ):
        case('320px English anchor '+source,lambda source=source,target=target,label=label:english_anchor(source,target,label))

    for w,h in ((320,800),(390,844),(1440,1000)):
        viewport(w,h)
        for prefix in ('','/en','/de','/id'):
            route=prefix+'/'
            case(f'{w}px question portal {route}',lambda route=route:home_question_portal(route))
        for prefix in ('','/en','/de'):
            for slug in ('umm-abbas','sirou-fi-alard','kitab-al-kutub','juhayman'):
                route=f'{prefix}/books/{slug}/'
                case(f'{w}px book synopsis {route}',lambda route=route:book_synopsis(route))
    viewport(390,844)
    for route in ('/','/en/','/de/','/id/'):
        case('Question portal no-JS '+route,lambda route=route:question_no_js(route))
    viewport(390,844)
    for route,lang in (('/','ar'),('/en/','en'),('/de/','de'),('/id/','id')):
        case('V13.3 lookup '+lang,lambda route=route,lang=lang:lookup_search(route,lang))
    for route in ('/','/en/','/de/','/id/'):
        case('V13.3 responsive thumbnails '+route,lambda route=route:mobile_home_assets(route))
    for source,target in EDITORIAL_PAIRS:
        lang=source.split('/')[1] if source.split('/')[1] in ('en','de','id') else 'ar'
        case('V13.3 related '+source+' -> '+target,lambda source=source,target=target,lang=lang:related_navigation(source,target,lang))
    case('V13.3 no-worker fallback',fallback_lookup)
    for route in ('/','/en/','/de/','/id/'):
        case('V13.6 policy '+route,lambda route=route:policy_probe(route))
    for route in ('/privacy/','/id/privacy/'):
        case('V13.6 consent tabs '+route,lambda route=route:consent_tabs(route))
finally:
    driver.quit()
    for width,items in THUMBNAILS.items():
        for batch in range(0,len(items),20):
            group=items[batch:batch+20];canvas=Image.new('RGB',(1040,365*((len(group)+3)//4)), '#e9e9e9');draw=ImageDraw.Draw(canvas)
            for i,(name,im) in enumerate(group):
                x=(i%4)*260;y=(i//4)*365;draw.text((x+3,y+3),name[:40],fill='black');canvas.paste(im,(x,y+20))
            canvas.save(OUT/f'contact-{width}-{batch//20+1}.png')
    summary={'total':len(results),'passed':sum(x['pass'] for x in results),'failed':sum(not x['pass'] for x in results),'results':results}
    (OUT/'report.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print('RC2_BROWSER_SUMMARY',json.dumps({k:v for k,v in summary.items() if k!='results'}),flush=True)
if any(not r['pass'] for r in results):raise SystemExit(1)
