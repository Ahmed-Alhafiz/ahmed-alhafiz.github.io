#!/usr/bin/env python3
from pathlib import Path
import sys,re,html,json,subprocess
from collections import Counter
from bs4 import BeautifulSoup
from PIL import Image,ImageOps
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'tools'))
from v13_3_editorial_links import PAIRS,LABELS,HEADINGS,related_section,work_index,verify
from v13_1_editorial_link_review import collect,locale
BASE="4a7e6a52f086bb4a74c445fec9c7a477b2cdfc8b"
def get(p):return (ROOT/p).read_text(encoding='utf-8')
def put(p,t):(ROOT/p).write_text(t,encoding='utf-8')
def once(text,old,new,path):
    assert text.count(old)==1,(str(path),'unexpected source',old[:80])
    return text.replace(old,new,1)
def patch(path,old,new):put(path,once(get(path),old,new,path))
def file(route):return route.lstrip('/')+'index.html'
index=work_index()
paths,old,_=collect(BASE)
assert {t for t in paths if len(old[t])<=1}=={t for s,t in PAIRS}
assert len(PAIRS)==50
stats=Counter()
for source,target in PAIRS:
    lang=locale(source)
    assert source in paths and target in paths and locale(target)==lang and source not in old[target],(source,target)
    p=file(source);raw=get(p);soup=BeautifulSoup(raw,'html.parser')
    target_soup=BeautifulSoup(get(file(target)),'html.parser')
    section=related_section(soup.main,lang)
    current=section.select('a.entry[href]')
    assert 1<=len(current)<=3,(source,target,'card count',len(current))
    assert not section.select(f'a[href="{target}"]'),(source,target,'duplicate')
    sections=[m[0] for m in re.finditer(r'<section><div class="sect">.*?</section>',raw,re.S) if BeautifulSoup(m[0],'html.parser').select_one('.sect h2') and BeautifulSoup(m[0],'html.parser').select_one('.sect h2').get_text(strip=True)==HEADINGS[lang]]
    assert len(sections)==1,(source,'section raw mismatch')
    original=sections[0]
    cards=list(re.finditer(r'<a class="entry" href="([^"]+)"[^>]*>.*?</a>',original,re.S))
    assert len(cards)==len(current),(source,'card mismatch')
    template=cards[-1][0]
    assert not re.search(r'\b(?:id|data-unit|data-support-unit|data-supplement)=',template)
    label=LABELS[index[lang][target][1]]
    title=target_soup.main.h1.get_text(' ',strip=True)
    assert title
    card=once(template,'href="'+cards[-1][1]+'"','href="'+target+'"',p)
    card,n=re.subn(r'<small>.*?</small>',lambda m:'<small><bdi lang="ar" dir="rtl">'+html.escape(label)+'</bdi></small>',card,flags=re.S)
    assert n==1
    card,n=re.subn(r'<h3>.*?</h3>',lambda m:'<h3>'+html.escape(title)+'</h3>',card,flags=re.S)
    assert n==1
    updated=once(raw,original,original[:-len('</section>')]+card+'</section>',p)
    assert updated.replace(card,'',1)==raw
    put(p,updated);stats['new_editorial_links']+=1
    if soup.main.select(f'a.prev[href="{target}"],a.after[href="{target}"]'):stats['also_in_sequential_navigation']+=1
    if index[lang][source][1]!=index[lang][target][1]:stats['cross_book_same_theme']+=1
# Responsive image variants, without changing original bytes or cropping.
homes=['index.html','en/index.html','de/index.html','id/index.html']
thumb_ids=set()
for p in homes:
    for m in re.finditer(r'<img\b[^>]*\bclass="thumb"[^>]*>',get(p)):
        n=re.search(r'\bsrc="/a/(\d+)\.webp"',m[0])
        assert n and 'loading="lazy"' in m[0] and 'srcset=' not in m[0],(p,m[0])
        thumb_ids.add(int(n[1]))
(ROOT/'a/thumbs').mkdir(exist_ok=True)
original_sizes={};variant_sizes={}
for n in sorted(thumb_ids):
    path=ROOT/f'a/{n}.webp'
    original_sizes[str(n)]=path.stat().st_size
    with Image.open(path) as src:
        im=ImageOps.exif_transpose(src).convert('RGB')
        assert im.size==(960,768),(n,im.size)
        variant_sizes[str(n)]={}
        for w in (160,320,480):
            dest=ROOT/f'a/thumbs/{n}-{w}.webp'
            im.resize((w,w*4//5),Image.Resampling.LANCZOS).save(dest,'WEBP',quality=86,method=6)
            with Image.open(dest) as check:assert check.size==(w,w*4//5)
            assert dest.stat().st_size<original_sizes[str(n)],(n,w)
            variant_sizes[str(n)][str(w)]=dest.stat().st_size
            stats['image_derivatives']+=1
for p in homes:
    raw=get(p)
    def cover(m):
        assert 'loading=' not in m[0]
        stats['lazy_home_covers']+=1
        return m[0][:-1]+' loading="lazy">'
    raw,n=re.subn(r'<img\b[^>]*\bclass="original-cover grid"[^>]*>',cover,raw)
    assert n==4,p
    def thumb(m):
        n=int(re.search(r'\bsrc="/a/(\d+)\.webp"',m[0])[1])
        srcset=', '.join(f'/a/thumbs/{n}-{w}.webp {w}w' for w in (160,320,480))+f', /a/{n}.webp 960w'
        sizes='(min-width:850px) 132px, (min-width:540px) 124px, (min-width:326px) 23vw, 75px'
        t=m[0].replace(f'src="/a/{n}.webp"',f'src="/a/thumbs/{n}-320.webp" srcset="{srcset}" sizes="{sizes}"')
        stats['responsive_thumbnails']+=1
        return t
    raw,n=re.subn(r'<img\b[^>]*\bclass="thumb"[^>]*>',thumb,raw)
    assert n==8,(p,n)
    put(p,raw)
# Explicitly handle Escape while a type=search input has focus (native Chrome
# may consume Escape to clear the field). Preserve all other keyboard behavior.
patch('a/main.js',""" listen(panel,'keydown',e=>{
  if(e.key==='Enter'&&e.target===input)""",""" listen(panel,'keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();panel.close();return}
  if(e.key==='Enter'&&e.target===input)""")
p='.github/visual-review/verify_rc2.py'
raw=get(p)
raw=once(raw,"import json\n","import json\nimport sys\n",p)
raw=once(raw,"from selenium.webdriver.support.ui import WebDriverWait\n","from selenium.webdriver.support.ui import WebDriverWait\nsys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))\nfrom v13_3_editorial_links import PAIRS as EDITORIAL_PAIRS\n",p)
raw=once(raw,"    show('lookup','header [data-open=lookup]')\n    field=find('#find-all')","    show('lookup','header [data-open=lookup]')\n    field=find('#find-all')\n    quick=WebDriverWait(driver,10,poll_frequency=.05)",p)
raw=once(raw,"        wait.until(lambda _:js(\"\"\"return [...document.querySelectorAll('#lookup-hits a.hit')].some(a=>new URL(a.href).pathname===arguments[0]&&a.querySelector('.snippet'))\"\"\",p))","        quick.until(lambda _:js(\"\"\"return [...document.querySelectorAll('#lookup-hits a.hit')].some(a=>new URL(a.href).pathname===arguments[0]&&a.querySelector('.snippet'))\"\"\",p),message='missing body phrase '+lang+' '+phase)",p)
raw=once(raw,"    wait.until(lambda _:bool(all_('#lookup-hits .no-hits')))\n    assert not all_('#lookup-hits a.hit'),lang\n    driver.switch_to.active_element.send_keys(Keys.ESCAPE)\n    wait.until(lambda _:not js('return document.getElementById(\"lookup\").open'))","    quick.until(lambda _:bool(all_('#lookup-hits .no-hits')),message='stale or missing empty results '+lang)\n    assert not all_('#lookup-hits a.hit'),lang\n    field.send_keys(Keys.ESCAPE)\n    quick.until(lambda _:not js('return document.getElementById(\"lookup\").open'),message='Escape did not close lookup '+lang)",p)
# Emit full trace only on a test failure to diagnose the exact assertion.
raw=once(raw,"        print('RC2_BROWSER_FAIL',name,str(exc)[:300],flush=True)","        print('RC2_BROWSER_FAIL',name,str(exc)[:300],flush=True)\n        traceback.print_exc()",p)
test=r'''
def mobile_home_assets(route):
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

'''
raw=once(raw,"def privacy(route):",test+"def privacy(route):",p)
raw=once(raw,"finally:\n    driver.quit()","    for route in ('/','/en/','/de/','/id/'):\n        case('V13.3 responsive thumbnails '+route,lambda route=route:mobile_home_assets(route))\n    for source,target in EDITORIAL_PAIRS:\n        lang=source.split('/')[1] if source.split('/')[1] in ('en','de','id') else 'ar'\n        case('V13.3 related '+source+' -> '+target,lambda source=source,target=target,lang=lang:related_navigation(source,target,lang))\n    case('V13.3 no-worker fallback',fallback_lookup)\nfinally:\n    driver.quit()",p)
put(p,raw)
verify(BASE)
assert stats['new_editorial_links']==50 and stats['lazy_home_covers']==16 and stats['responsive_thumbnails']==32
print('V13_3_GENERATED',json.dumps({'counts':dict(stats),'original_sizes':original_sizes,'variant_sizes':variant_sizes},ensure_ascii=False),flush=True)
subprocess.run(['node','tools/search_worker_integrity.js'],check=True)
subprocess.run(['python','-m','py_compile','.github/visual-review/verify_rc2.py','tools/v13_3_editorial_links.py'],check=True)
