#!/usr/bin/env python3
from pathlib import Path
import hashlib
import html
import json
import re
import subprocess
import unicodedata
from collections import Counter
from bs4 import BeautifulSoup

ROOT=Path.cwd()
BASE="5a9ccebcb0b89112f8a412f953dd32984279b4f6"
BRANCH="review/v13-2-20261225"
def get(path): return (ROOT/path).read_text(encoding='utf-8')
def put(path,text): (ROOT/path).write_text(text,encoding='utf-8')
def once(text,old,new,path):
    assert text.count(old)==1,(path,'unexpected original',old[:70])
    return text.replace(old,new,1)
def patch(path,old,new):
    put(path,once(get(path),old,new,path))
def words(text):
    text=unicodedata.normalize('NFKC',html.unescape(text))
    text=''.join(c for c in text if unicodedata.category(c)!='Mn').casefold()
    return re.findall(r'[^\W_]+',text,flags=re.UNICODE)
def digest(tokens):return hashlib.sha256(' '.join(tokens).encode()).hexdigest()
def note_excerpt(node):
    tokens=words(node.get_text(' ',strip=True))
    assert len(tokens)>=5, ('short excerpt',len(tokens))
    fingerprints.add((len(tokens),digest(tokens[:7]),digest(tokens)))
def protected(markup,path):
    assert not re.search(r'data-(?:unit|support-unit|supplement)\s*=',markup), (path,'protected editorial unit inside removed UI')
def findall(rx,s):return list(re.finditer(rx,s,re.S|re.I))

BUTTON=r'<button\b(?=[^>]*\bdata-open\s*=\s*["\x27]passage["\x27])[^>]*>.*?</button\s*>'
DIALOG=r'<dialog\b(?=[^>]*\bid\s*=\s*["\x27]passage["\x27])[^>]*>.*?</dialog\s*>'
FIGURE=r'<figure\b[^>]*>.*?</figure\s*>'
HOMES={
'index.html':('رواية تاريخية فكرية · كتاب الكتب','من سقوط بغداد إلى شقحب: تاريخ الهزيمة وسؤال النهوض.'),
'en/index.html':('Historical novel · Kitab al-Kutub','From the fall of Baghdad to Shaqhab: an age of defeat and renewal.'),
'de/index.html':('Historischer Roman · Kitab al-Kutub','Von Bagdads Fall bis Shaqhab: eine Epoche zwischen Niederlage und Neubeginn.'),
'id/index.html':('Novel sejarah · Kitab al-Kutub','Dari jatuhnya Baghdad hingga Shaqhab: zaman antara kekalahan dan kebangkitan.')
}
BOOK=re.compile(r'^(?:(?:en|de)/)?books/(?:umm-abbas|sirou-fi-alard|kitab-al-kutub|juhayman)/index\.html$')
counts=Counter()
fingerprints=set()
changed=[]
for path in sorted(p for p in ROOT.rglob('*.html') if '.git' not in p.parts):
    rel=path.relative_to(ROOT).as_posix()
    old=get(rel);new=old
    soup=BeautifulSoup(old,'html.parser')
    buttons=findall(BUTTON,old);dialogs=findall(DIALOG,old)
    assert len(buttons)==len(soup.select('button[data-open=passage]')),(rel,'button mismatch')
    assert len(dialogs)==len(soup.select('dialog#passage')),(rel,'dialog mismatch')
    for m in dialogs:
        protected(m[0],rel)
        d=BeautifulSoup(m[0],'html.parser')
        verses=d.select('.verse')
        assert verses,(rel,'no excerpt body')
        for node in verses: note_excerpt(node)
    for m in buttons:protected(m[0],rel)
    if buttons or dialogs:
        assert buttons and len(dialogs)==1,(rel,'dangling excerpt control')
        new=re.sub(BUTTON,'',new,flags=re.S|re.I)
        new=re.sub(DIALOG,'',new,flags=re.S|re.I)
        counts['removed_buttons']+=len(buttons);counts['removed_dialogs']+=len(dialogs)
        if BOOK.fullmatch(rel):counts['book_dialogs']+=1
        else:counts['reading_dialogs']+=1
    if BOOK.fullmatch(rel):
        q=soup.select('.bookinfo figure')
        assert len(q)==1 and len(q[0].select('blockquote'))==1,(rel,'book quote mismatch')
        note_excerpt(q[0].select_one('blockquote'))
        figs=[m[0] for m in findall(FIGURE,new) if BeautifulSoup(m[0],'html.parser').get_text(' ',strip=True)==q[0].get_text(' ',strip=True)]
        assert len(figs)==1,(rel,'book quote raw mismatch')
        protected(figs[0],rel);new=once(new,figs[0],'',rel)
        counts['removed_book_quotes']+=1
    if rel in HOMES:
        teaser=soup.select_one('.opening .prologue blockquote')
        assert teaser is not None,rel
        note_excerpt(teaser)
        matches=findall(r'(<div class="prologue"><div class="overline">).*?(</div>)<blockquote\b[^>]*>.*?</blockquote>',new)
        assert len(matches)==1,rel
        m=matches[0];protected(m[0],rel)
        label,copy=HOMES[rel]
        new=once(new,m[0],m[1]+html.escape(label)+m[2]+'<p class="hero-teaser">'+html.escape(copy)+'</p>',rel)
        counts['rewritten_home_quotes']+=1
    # Cache-bust the shared refined controls without changing source paths.
    if 'href="/a/style.css"' in new:
        new=once(new,'href="/a/style.css"','href="/a/style.css?v=13.2"',rel)
        counts['stylesheet_refs']+=1
    if new!=old:
        candidate=BeautifulSoup(new,'html.parser')
        assert not candidate.select('[data-open=passage], dialog#passage'),rel
        # The exact ordered article body is preserved after removing injected controls.
        if soup.select_one('main.reader .prosebody'):
            for b in soup.select('main.reader .prosebody button[data-open=passage]'):b.decompose()
            a=soup.select_one('main.reader .prosebody');b=candidate.select_one('main.reader .prosebody')
            assert b and str(a)==str(b),(rel,'reading body changed')
        for selector in ('img','link[rel=canonical]','link[rel=alternate]','script[type="application/ld+json"]'):
            assert [str(x) for x in soup.select(selector) if not x.find_parent('dialog',id='passage')]==[str(x) for x in candidate.select(selector)],(rel,selector)
        put(rel,new);changed.append(rel)
assert counts['removed_book_quotes']==12 and counts['book_dialogs']==12 and counts['rewritten_home_quotes']==4
assert counts['reading_dialogs']>=250,counts
print('REMOVAL_COUNTS',json.dumps(counts,ensure_ascii=False),flush=True)

# Keep the visual hierarchy, but move action styling into a unified elegant system.
css=r'''
/* V13.2 — restrained, touch-friendly actions; no manuscript excerpts. */
.opening .prologue .hero-teaser {
  color: #fff4df; font: 700 clamp(27px,6.1vw,38px)/1.52 var(--h);
  text-wrap: balance; margin: 8px auto 16px; max-width: 550px;
}
@media(min-width:800px){
  .opening .prologue .hero-teaser { font-size:clamp(35px,3.55vw,49px); margin:15px 0 24px; }
}
.home .heroacts .novel-link,
.book .bookacts > a,
.home-author-intro .actions > a,
.biocard .actions > a,
.reader .closing > a.cta {
  display:inline-flex; align-items:center; justify-content:center;
  min-height:48px; min-width:44px; max-width:100%;
  padding:10px 19px; border:1px solid color-mix(in srgb,var(--gold) 60%,transparent);
  border-radius:8px; gap:9px; text-align:center; text-decoration:none;
  line-height:1.55; white-space:normal; overflow-wrap:anywhere;
  color:var(--gold); background:var(--panel);
  transition:background-color .18s,border-color .18s,color .18s;
}
.home .heroacts .novel-link{
  background:#151519dd; color:#f6ebd9; border-color:#c5a36d;
  padding-inline:24px;
}
.book .bookacts { display:flex; flex-wrap:wrap; gap:10px; align-items:stretch; }
.book .bookacts > a.readlink,
.book .bookacts > a:only-child,
.home-author-intro .actions > a.primary {
  background:var(--paper); color:var(--ink); border-color:var(--paper);
  font-weight:600; box-shadow:0 3px 12px #0002;
}
.book .bookacts > a.under { text-decoration:none; margin:0; }
.book .bookacts > a:hover,
.home-author-intro .actions > a:hover,
.biocard .actions > a:hover,
.reader .closing > a.cta:hover,
.home .heroacts .novel-link:hover {
  background:var(--gold); color:var(--ink); border-color:var(--gold);
}
.book .displayCover .zoom-hint {
  align-self:center; justify-content:center; min-height:44px;
  padding:5px 13px; border:1px solid var(--line); border-radius:7px;
  color:var(--soft); background:var(--panel);
}
.book .displayCover:hover .zoom-hint {border-color:var(--gold);color:var(--gold)}
.book #ordering .contact{
  border:1px solid var(--line); border-radius:8px; padding:12px 14px;
  min-height:48px; margin-block:8px; background:var(--panel);
  text-decoration:none; transition:border-color .18s,background-color .18s;
}
.book #ordering .contact:hover{border-color:var(--gold);background:var(--tint)}
.book #ordering .contact bdi{min-width:0;overflow-wrap:anywhere}
@media(max-width:480px){
  .book .bookacts > a{flex:1 1 135px}
  .book .bookacts > a:only-child{flex:0 1 auto;min-width:min(100%,190px)}
  .home-author-intro .actions{gap:9px}
  .home-author-intro .actions > a{flex:1 1 120px;padding-inline:12px}
}
@media(prefers-reduced-motion:reduce){
  .home .heroacts .novel-link,.book .bookacts>a,.home-author-intro .actions>a,
  .biocard .actions>a,.reader .closing>a.cta,.book #ordering .contact{transition:none}
}
'''
put('a/style.css',get('a/style.css').rstrip()+'\n'+css)
# Existing tests now forbid the author-withdrawn surface; no manuscript text in tests.
patch('tools/book_synopsis_integrity.py',
'''        assert page.select_one('main button[data-open="passage"]') and page.select_one("dialog#passage"), (path,"book excerpt lost")''',
'''        assert not page.select('[data-open="passage"], dialog#passage, .bookinfo figure'), (path,"manuscript excerpt survived")
        assert page.select_one(".bookacts a[href]") and page.select_one("dialog#fullcover"), (path,"book actions or cover lost")''')
patch('tools/rc2_ux_integrity.py','from book_synopsis_integrity import verify as verify_book_synopses',
'''from book_synopsis_integrity import verify as verify_book_synopses
from no_book_excerpts import verify as verify_no_book_excerpts''')
patch('tools/rc2_ux_integrity.py','    verify_book_synopses()','    verify_book_synopses()\n    verify_no_book_excerpts()')
patch('tools/rc2_ux_integrity.py',
'''                check(b.select_one('button[data-open=passage]') is not None,route+' excerpt missing')
                check(b.select_one('dialog#passage') is not None,route+' excerpt destination missing')''',
'''                check(not b.select('[data-open=passage],dialog#passage,.bookinfo figure'),route+' manuscript excerpt remains')
                check(b.select_one('.bookacts a[href]') is not None,route+' book action missing')''')
# The previous reader puts excerpt text in a separate dialog. Ignore only
# these old ancillary blocks, never a quotation in the actual research body.
patch('tools/content_parity_review.py','    for el in root.select(BLOCKS):\n',
'''    for el in root.select(BLOCKS):
        if el.find_parent("dialog", id="passage"):
            continue
''')
p='.github/visual-review/verify_rc2.py'
patch(p,'''    assert all_('main button[data-open="passage"]') and all_('dialog#passage'),route''',
'''    assert not all_('main [data-open="passage"]') and not all_('dialog#passage') and not all_('.bookinfo figure'),route
    links=all_('main .bookacts a[href]')
    assert links,route
    assert js("""return [...document.querySelectorAll('main .bookacts a')].every(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>=44&&r.height>=44&&r.left>=-1&&r.right<=innerWidth+1&&parseFloat(s.borderRadius)>=7})"""),route
    action=next(e for e in links if urlsplit(e.get_attribute('href')).fragment in ('ordering','research'))
    fragment=urlsplit(action.get_attribute('href')).fragment
    click(action)
    wait.until(lambda _:urlsplit(driver.current_url).fragment==fragment)
    assert js('return !!document.getElementById(arguments[0])',fragment),route''')
# Every page's standard browser geometry test checks hidden DOM as well.
patch(p,'def geometry(route):\n    open_page(route)',
'''def geometry(route):
    open_page(route)
    assert not all_('[data-open=passage],dialog#passage'),route''')
# All home tests already click the novel link at three sizes; verify it is an
# editorial teaser, not an extract, and use the new action styling.
patch(p,'''    assert not all_('main [data-open="passage"]') and not all_('dialog#passage'),route''',
'''    assert not all_('main [data-open="passage"]') and not all_('dialog#passage') and not all_('.opening .prologue blockquote'),route
    assert all_('.opening .hero-teaser'),route''')
patch('.github/workflows/redesign-parity-review.yml',
"    if: startsWith(github.head_ref, 'review/v13-rc2-') || startsWith(github.head_ref, 'review/v13-1-')",
"    if: startsWith(github.head_ref, 'review/v13-rc2-') || startsWith(github.head_ref, 'review/v13-1-') || startsWith(github.head_ref, 'review/v13-2-')")
# Preserve all original protected-source verifiers.
verifier="#!/usr/bin/env python3\n\"\"\"Prevent manuscript excerpts from returning to the public HTML or text assets.\n\nFingerprints record normalized word sequences, never the manuscript itself.\nThe audit preserves independent research prose, religious/source quotations\nand article-search snippets. Historical Git commits and external caches are\nnot altered or claimed erased.\n\"\"\"\nimport hashlib\nimport html\nimport json\nfrom pathlib import Path\nimport re\nimport shutil\nimport subprocess\nimport unicodedata\nfrom collections import defaultdict\nfrom bs4 import BeautifulSoup\n\nROOT = Path(__file__).resolve().parents[1]\nFINGERPRINTS = __FINGERPRINTS__\nSELECTOR = '[data-open=\"passage\"], dialog#passage, [id=\"passage-label\"], a[href=\"#passage\"]'\nBOOK_PAGE = re.compile(r'^(?:(?:en|de)/)?books/(?:umm-abbas|sirou-fi-alard|kitab-al-kutub|juhayman)/index\\.html
put('tools/no_book_excerpts.py',verifier.replace('__FINGERPRINTS__',repr(sorted(fingerprints)),1))
# State and handoff: do not claim new gates passed before the run.
p='HANDOFF.md'
put(p,'''# 2026-12-25 — V13.2 manuscript withdrawal and action refinement

Author requested no manuscript excerpts anywhere. Removed explicit excerpt controls and their actual HTML dialog text in all language editions, book-page quote figures, and the quoted home opening (replaced with fresh non-manuscript teaser copy). Article text, source quotations, book synopses, publication status, artwork, covers, and links preserved. Refined visible navigation actions and publisher cards; shared stylesheet cache-busted. Added a public-source audit using hashes of the removed passages; no text of the manuscripts is copied into the test. Historical Git history, external caches and unrecognized extracts are not guaranteed erased. Release candidate requires protected PR and fresh CI before any publication. Baseline: '''+BASE+'''. See PROJECT_STATE.json.

'''+get(p))
p='PROJECT_STATE.json'
j=json.loads(get(p));j.update(branch=BRANCH,head_sha=BASE,head_sha_semantics='Published V13.1 baseline; V13.2 candidate requires fresh release gates.',status='v13_2_candidate_verification_pending',updated_at='2026-12-25',current_task='Remove all manuscript excerpt surfaces and refine buttons.',next_action='Open protected PR, verify candidate and publish only after gates pass.')
j['v13_2_checkpoint']={'base':BASE,'scope':'Author-directed manuscript excerpt withdrawal across current site HTML and refined visible actions; original research and synopses preserved.','generation_counts':dict(counts),'remaining':['fresh CI','live deployment verification','known excerpt fingerprint sweep','external caches and historical Git history not erased']}
put(p,json.dumps(j,ensure_ascii=False,indent=2)+'\n')
# Run the verification and report any residual known text. A failure is an
# explicit release blocker; preserve branch changes for review rather than
# claiming success or deleting unrelated editorial material.
subprocess.run(['python','-m','py_compile','tools/no_book_excerpts.py','tools/book_synopsis_integrity.py','tools/rc2_ux_integrity.py','tools/content_parity_review.py','.github/visual-review/verify_rc2.py'],check=True)
r=subprocess.run(['python','tools/no_book_excerpts.py'])
print('GENERATION_SCAN_EXIT',r.returncode,flush=True)
)\nTEXT_EXTENSIONS = {'.html','.json','.js','.cjs','.xml','.md','.txt','.svg','.webmanifest','.css','.py','.yml','.yaml'}\n\ndef words(text):\n    text = unicodedata.normalize(\"NFKC\", html.unescape(text))\n    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn').casefold()\n    return re.findall(r'[^\\W_]+', text, flags=re.UNICODE)\n\ndef digest(tokens):\n    return hashlib.sha256(' '.join(tokens).encode('utf-8')).hexdigest()\n\ndef extract_text(path, raw):\n    if path.suffix.lower() in {'.html','.xml','.svg'}:\n        return BeautifulSoup(raw, 'html.parser').get_text(' ',strip=True)\n    # Search/metadata assets may escape Unicode.\n    return re.sub(r'\\\\u([0-9a-fA-F]{4})',lambda m: chr(int(m[1],16)),raw)\n\ndef fingerprint_matches(text):\n    tokens = words(text)\n    by_prefix = defaultdict(dict)\n    for count,prefix,full in FINGERPRINTS:\n        by_prefix[min(7,count)].setdefault(prefix,[]).append((count,full))\n    matches=set()\n    for prefix_len, lookup in by_prefix.items():\n        for i in range(len(tokens)-prefix_len+1):\n            h=digest(tokens[i:i+prefix_len])\n            for count,full in lookup.get(h,()):\n                if i+count<=len(tokens) and digest(tokens[i:i+count])==full:\n                    matches.add(full)\n    return matches\n\ndef verify(root=ROOT, scan_history_documents=True):\n    paths = sorted(p for p in root.rglob('*.html') if '.git' not in p.parts)\n    errors=[]\n    count=0\n    for path in paths:\n        rel=path.relative_to(root).as_posix()\n        page=BeautifulSoup(path.read_text(encoding='utf-8'),'html.parser')\n        if page.select(SELECTOR):\n            errors.append((rel,'excerpt UI or dialog'))\n        if BOOK_PAGE.fullmatch(rel):\n            count+=1\n            if page.select('.bookinfo figure') or not page.select_one('.bookacts a[href]') or not page.select_one('dialog#fullcover'):\n                errors.append((rel,'book quote or lost actions/cover'))\n        if rel in {'index.html','en/index.html','de/index.html','id/index.html'}:\n            if page.select('.opening .prologue blockquote') or not page.select_one('.opening .hero-teaser') or not page.select_one('.heroacts a.novel-link'):\n                errors.append((rel,'homepage quote or missing teaser/link'))\n    assert count==12, count\n    scanned=0\n    pdfs=0\n    # Current working-tree text only, not immutable Git history. Include docs\n    # and search assets, but skip .git, binary files and dependency caches.\n    for path in sorted(root.rglob('*')):\n        if not path.is_file() or any(x in {'.git','__pycache__','node_modules','.venv'} for x in path.relative_to(root).parts):\n            continue\n        rel=path.relative_to(root).as_posix()\n        suffix=path.suffix.lower()\n        if suffix=='.pdf':\n            if not shutil.which('pdftotext'):\n                continue\n            raw=subprocess.run(['pdftotext','-layout',str(path),'-'],check=True,capture_output=True,text=True).stdout\n            pdfs+=1\n        elif suffix in TEXT_EXTENSIONS:\n            # Tests and internal governance are also scanned for literal copies,\n            # without changing prior historical records automatically.\n            try: raw=path.read_text(encoding='utf-8')\n            except UnicodeDecodeError: continue\n            raw=extract_text(path,raw)\n            scanned+=1\n        else:\n            continue\n        hits=fingerprint_matches(raw)\n        if hits:\n            errors.append((rel,'known manuscript sequence',len(hits)))\n    print('NO_BOOK_EXCERPTS',json.dumps({'html_pages':len(paths),'book_pages':count,'text_files':scanned,'pdf_files':pdfs,'fingerprints':len(FINGERPRINTS),'issues':errors},ensure_ascii=False),flush=True)\n    if errors:\n        raise AssertionError('Known excerpts or broken book UI remain; see file names in report.')\n\nif __name__=='__main__':\n    verify()\n"
put('tools/no_book_excerpts.py',verifier.replace('__FINGERPRINTS__',repr(sorted(fingerprints)),1))
# State and handoff: do not claim new gates passed before the run.
p='HANDOFF.md'
put(p,'''# 2026-12-25 — V13.2 manuscript withdrawal and action refinement

Author requested no manuscript excerpts anywhere. Removed explicit excerpt controls and their actual HTML dialog text in all language editions, book-page quote figures, and the quoted home opening (replaced with fresh non-manuscript teaser copy). Article text, source quotations, book synopses, publication status, artwork, covers, and links preserved. Refined visible navigation actions and publisher cards; shared stylesheet cache-busted. Added a public-source audit using hashes of the removed passages; no text of the manuscripts is copied into the test. Historical Git history, external caches and unrecognized extracts are not guaranteed erased. Release candidate requires protected PR and fresh CI before any publication. Baseline: '''+BASE+'''. See PROJECT_STATE.json.

'''+get(p))
p='PROJECT_STATE.json'
j=json.loads(get(p));j.update(branch=BRANCH,head_sha=BASE,head_sha_semantics='Published V13.1 baseline; V13.2 candidate requires fresh release gates.',status='v13_2_candidate_verification_pending',updated_at='2026-12-25',current_task='Remove all manuscript excerpt surfaces and refine buttons.',next_action='Open protected PR, verify candidate and publish only after gates pass.')
j['v13_2_checkpoint']={'base':BASE,'scope':'Author-directed manuscript excerpt withdrawal across current site HTML and refined visible actions; original research and synopses preserved.','generation_counts':dict(counts),'remaining':['fresh CI','live deployment verification','known excerpt fingerprint sweep','external caches and historical Git history not erased']}
put(p,json.dumps(j,ensure_ascii=False,indent=2)+'\n')
# Run the verification and report any residual known text. A failure is an
# explicit release blocker; preserve branch changes for review rather than
# claiming success or deleting unrelated editorial material.
subprocess.run(['python','-m','py_compile','tools/no_book_excerpts.py','tools/book_synopsis_integrity.py','tools/rc2_ux_integrity.py','tools/content_parity_review.py','.github/visual-review/verify_rc2.py'],check=True)
r=subprocess.run(['python','tools/no_book_excerpts.py'])
print('GENERATION_SCAN_EXIT',r.returncode,flush=True)
