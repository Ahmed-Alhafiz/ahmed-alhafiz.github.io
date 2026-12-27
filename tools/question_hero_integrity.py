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
 'a/2-hero.webp':'19664d58f647fe50f5bc579e013db1373f32681e',
 'a/5-hero.webp':'0e11449b60e386c33ab09821cad216d96ecec671',
 'a/8-hero.webp':'d255edce4f31d3355afeedc66cd49dcf7bbb300c',
 'a/11-hero.webp':'23e1ab48f490cb7f1b0548ff4831c524f3819a48',
 'a/105-hero.webp':'c839647f5e1d1b9d9662ede81937b3654e498361',
 'a/108-hero.webp':'21fba62588ec7b98e4c1d41e4b0c7e406e4a027c',
 'a/109-hero.webp':'71c9db9618fed205259745fda7cec12e2cd2ff4b',
 'a/110-hero.webp':'8738e85cb594902d24eac0a3e4cd27890c722da8',
 'a/111-hero.webp':'ffc18adf9db547c146794f2611828d33b844fc0b',
 'a/112-hero.webp':'620eebab95fc9e6aafa2ff4652592e805550dcab',
 'a/113-hero.webp':'9b6a2c28e33bf5f170d3caefec6c003edd41da65',
 'a/115-hero.webp':'3982bf845b7215d6a9c4548e6e358e6b591acbec',
 'a/116-hero.webp':'866e8cbf7c421edaa9581106df4081c77d7ae53a',
 'a/117-hero.webp':'c207f0ea97f9330862be8db0df6d09c31267548b',
 'a/201-hero.webp':'6daa73ed928ef985e22e840bdec8953a9e74fe5d',
 'a/203-hero.webp':'fec95dbc6c82fed06942ebfae4cbc61aab2643df',
 'a/204-hero.webp':'30756f53dd17e6e30afbdfe2ae1e768e30f9596f',
 'a/105.webp':'bd30ff484af7147e8aa85069e4559ef73e86ffad',
 'a/105-s.webp':'3bbb80f84dd0e5c2a2d04adaf2ccc2ce0e1bcd22',
 'a/108.webp':'c12756f5ac1c92cc6f352cd721108467dff2ae3a',
 'a/108-s.webp':'a70f1dc5ebbacb6ab3e9b8236bf5ccc4422c68be',
 'a/109.webp':'6b3a722e9461499958fca5708561eb9e22e13bfb',
 'a/109-s.webp':'ae8ffd268c170af8a55c023f4b9d2284c0e40b70',
 'a/110.webp':'4af11097b43672d17cd353115c822615ccf4a4c2',
 'a/110-s.webp':'7ebcbca505fff4590fd9092bb1591ef6369af223',
 'a/111.webp':'c054b15b2041542ddb052b74cb584c37b3c94674',
 'a/111-s.webp':'8ed6903d3dcca2166ebf7b9c0646c9e186361e0a',
 'a/112.webp':'9e902c793bca859e2ada27d80c139e2f71c5e758',
 'a/112-s.webp':'baecd2342f716331c12c7327dfeaea466b8a99d8',
 'a/113.webp':'a1512c3e7bac6211b2e12c9f2bf4d7e355759a0c',
 'a/113-s.webp':'2a33d80c85aa4d4fee2c4ad23469994391256f9c',
 'a/115.webp':'a69430575c8cfea3a9bc0d4713f04cabcb012007',
 'a/115-s.webp':'03262dd8d0750e1ef8546ab8dd554c6d024ec48f',
 'a/116.webp':'ac2efad09e06358bd80ed8debdd1183a1a1f0ffb',
 'a/116-s.webp':'99853ba2283e0b5d5f08753b4e15f1d067b2c431',
 'a/117.webp':'6fac6f323b72373321e195ec0b6f55bd6fca3d26',
 'a/117-s.webp':'1aaabdaab69c0d142b5d6abbf855e6f0a1d099b6',
 'a/201.webp':'37b73ad106a9dc531b46e69aeac90119aa2f89b1',
 'a/201-s.webp':'1b45f5c022ab824831ac078f536ae2e69386c74c',
 'a/203.webp':'aa310892ea338df5ac3cbb573ac7f9bb608bdcf2',
 'a/203-s.webp':'dee22a6c8c770c0fe2aa8f15bf0d07e680d200b2',
 'a/204.webp':'ae65be41fd546229a7e6c4126de4fad44422b452',
 'a/204-s.webp':'a23a106d5c5439b0efef565f318b4070851e5f02',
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
    assert all((ROOT/f'a/{n}-s.webp').stat().st_size<90000 for n in (2, 5, 8, 11, 105, 108, 109, 110, 111, 112, 113, 115, 116, 117, 201, 203, 204))
    for n in (2, 5, 8, 11, 105, 108, 109, 110, 111, 112, 113, 115, 116, 117, 201, 203, 204):
        assert (ROOT/f'a/{n}-hero.webp').stat().st_size < (ROOT/f'a/{n}.webp').stat().st_size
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
        assert len(soup.select('script[src="/a/question-hero.js?v=18.1"][defer][fetchpriority="high"]'))==1
        assert len(soup.select('link[href="/a/question-hero.css?v=17.0"]'))==1
        assert not hero.select('blockquote,[data-open=passage],dialog')
        model=json.loads(hero.select_one('#question-hero-data').get_text())
        assert model['lang']==lang and '{n}' in model['countLabel'] and '{total}' in model['countLabel']
        qs=model['questions']
        assert len(qs)==30 and len({q['href'] for q in qs})==30 and len({q['question'] for q in qs})==30
        assert {q['art'] for q in qs}=={2, 204, 5, 8, 105, 201, 11, 108, 109, 110, 111, 112, 113, 203, 115, 116, 117}
        assert set(model['artAlts'])=={str(q['art']) for q in qs} and all(model['artAlts'].values())
        for i,q in enumerate(qs,1):
            href=q['href'];want=prefix+'/'
            assert q['id']==f'q{i:02}' and q['question'][-1] in ('?','؟') and 15<len(q['question'])<=150
            assert q['category'] and q['cta'] and q['art'] in (2, 5, 8, 11, 105, 108, 109, 110, 111, 112, 113, 115, 116, 117, 201, 203, 204)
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
        img,=hero.select('.painting > noscript > img')
        assert img['src']==f"/a/{q['art']}-s.webp" and img['alt']==model['artAlts'][str(q['art'])] and img['fetchpriority']=='high' and img.get('loading')!='lazy'
        assert img['sizes']=='(max-width:799px) 100vw, clamp(630px, 68vw, 796px)'
        assert img['srcset']==f"/a/{q['art']}-s.webp 600w, /a/{q['art']}-hero.webp 800w, /a/{q['art']}.webp 960w"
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
