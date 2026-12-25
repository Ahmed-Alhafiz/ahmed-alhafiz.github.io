#!/usr/bin/env python3
"""Verify all localized question destinations, fallback, original art and privacy boundaries."""
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
import hashlib,json,re
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://ahmedalhafiz.com'
ART={
 'a/11-s.webp':'30f2d91b64284af33a6bb7bebebb30decbf12c4f',
 'a/11.webp':'e6ea6bb0678cf7ad3a18d7696bb50cc7720359ab',
 'a/2-s.webp':'fef2bfb625277b6e4013ddabdcb8c2a418bdc300',
 'a/2.webp':'d7fb4415bde96c1fd80f246d7ea03ac0b809fa10',
 'a/5-s.webp':'f4aa93ba5ecd981e80966c7ad79b336eaf4bc383',
 'a/5.webp':'ec570a7545dbc29c8acf90119db0b68066e5951f',
 'a/8-s.webp':'95991781b5118329c16a786d3e80e8ef7443141a',
 'a/8.webp':'d613bf9f7a51a46c0a3e4644fa5d6f5f40f31112',
}
def blob(path):
    raw=path.read_bytes()
    return hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
def verify():
    routes={urlsplit(x.text).path for x in ET.parse(ROOT/'sitemap.xml').getroot().findall('.//{*}loc')}
    for path,sha in ART.items():
        p=ROOT/path
        assert p.is_file() and blob(p)==sha,(path,'approved original art changed')
    assert all((ROOT/f'a/{n}-s.webp').stat().st_size<90000 for n in (2,5,8,11))
    checked=0
    for lang in ('ar','en','de','id'):
        prefix='' if lang=='ar' else '/'+lang
        path=ROOT/prefix.lstrip('/')/'index.html'
        soup=BeautifulSoup(path.read_text(encoding='utf-8'),'html.parser')
        assert soup.html['lang']==lang and soup.html['dir']==('rtl' if lang=='ar' else 'ltr')
        assert len(soup.select('h1'))==1 and soup.select_one('.home-author-intro h1'),(lang,'author identity lost')
        assert len(soup.select('main img.original-cover.grid'))==4,(lang,'book cards lost')
        assert len(soup.select('.opening[data-question-hero]'))==1,(lang,'missing or duplicate hero')
        hero=soup.select_one('.opening[data-question-hero]')
        assert hero['aria-label'] and len(hero.select('img'))==1
        assert len(hero.select('a[href]'))==1,(lang,'one clear primary action')
        assert len(soup.select('script[src="/a/question-hero.js?v=14.0"][defer]'))==1
        assert len(soup.select('link[href="/a/question-hero.css?v=14.0"]'))==1
        assert not hero.select('blockquote,[data-open=passage],dialog')
        model=json.loads(hero.select_one('#question-hero-data').get_text())
        assert model['lang']==lang and '{n}' in model['countLabel'] and '{total}' in model['countLabel']
        qs=model['questions']
        assert len(qs)==30 and len({q['href'] for q in qs})==30 and len({q['question'] for q in qs})==30
        assert {q['art'] for q in qs}=={2,5,8,11}
        assert set(model['artAlts'])=={'2','5','8','11'} and all(model['artAlts'].values())
        for i,q in enumerate(qs,1):
            href=q['href'];want=prefix+'/'
            assert q['id']==f'q{i:02}' and q['question'][-1] in ('?','؟') and 15<len(q['question'])<=150
            assert q['category'] and q['cta'] and q['art'] in (2,5,8,11)
            assert re.fullmatch(r'/(?:en/|de/|id/)?(?:articles|books)/[a-z0-9-]+/',href),(lang,href)
            assert href.startswith(want) and href in routes,(lang,href,'missing canonical route')
            target=BeautifulSoup((ROOT/href.lstrip('/')/'index.html').read_text(encoding='utf-8'),'html.parser')
            assert target.html['lang']==lang and target.select_one('link[rel=canonical]')['href']==ORIGIN+href,(lang,href,'destination language/canonical')
            assert target.select_one('main.reader,main.book'),(lang,href,'not a reading or book page')
            if '/books/' in href:
                assert target.select_one('#ordering'),(lang,href,'book not officially published')
            checked+=1
        q=qs[0];link=hero.select_one('[data-hero-link]')
        assert link['href']==q['href'] and link['data-question-id']==q['id'] and hero.select_one('[data-hero-cta]').get_text()==q['cta']
        assert hero.select_one('[data-hero-question]').get_text()==q['question'] and hero.select_one('[data-hero-category]').get_text()==q['category']
        img=hero.select_one('img')
        assert img['src']==f"/a/{q['art']}-s.webp" and img['alt']==model['artAlts'][str(q['art'])] and img['fetchpriority']=='high' and img.get('loading')!='lazy'
        assert img['srcset']==f"/a/{q['art']}-s.webp 600w, /a/{q['art']}.webp 960w"
        assert hero.select_one('[data-hero-controls]').has_attr('hidden') and len(hero.select('button[aria-label]'))==2
        if lang=='ar':
            assert q['question']=='هل بدأ الكون داخل الزمن، أم بدأ الزمن مع الكون؟'
            assert qs[18]['href']=='/books/umm-abbas/' and qs[19]['href']=='/books/sirou-fi-alard/'
    css=(ROOT/'a/question-hero.css').read_text()
    script=(ROOT/'a/question-hero.js').read_text()
    assert not re.search(r'(?:url\(\s*["\']?|@import\s+["\'])(?:https?:)?//',css,re.I)
    assert 'prefers-reduced-motion:reduce' in css and 'var(--h)' in css and 'var(--gold)' in css
    assert not re.search(r'\b(?:eval|fetch|setInterval)\s*\(|\.innerHTML\s*=',script)
    assert "localStorage.getItem(consentKey)==='granted'" in script
    assert 'localStorage.setItem' not in script and 'document.cookie' not in script
    assert checked==120
    print('QUESTION_HERO_STATIC',json.dumps({'localized_questions':checked,'original_art_files':len(ART),'fallbacks':4,'broken_or_cross_language_destinations':0,'unpublished_book_ctas':0}),flush=True)
if __name__=='__main__':verify()
