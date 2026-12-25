#!/usr/bin/env python3
from pathlib import Path
import re,json,subprocess
from collections import Counter
from bs4 import BeautifulSoup
ROOT=Path.cwd()
URL='https://medium.com/@AhmedAlhafiz'
BASE="78a42bc38b496e2612be0baec5eba56f0933b104"
def get(p):return (ROOT/p).read_text(encoding='utf-8')
def put(p,t):(ROOT/p).write_text(t,encoding='utf-8')
def once(s,a,b,p):
    assert s.count(a)==1,(str(p),'unexpected source',a[:90])
    return s.replace(a,b,1)
def patch(p,a,b):put(p,once(get(p),a,b,p))
copy={
'about/index.html':('القنوات الخارجية المثبتة حاليًا هي Medium وInstagram فقط، إضافة إلى البريد المنشور في قسم التواصل.','قنوات التواصل الخارجية المدرجة هي Instagram والبريد الإلكتروني. تُنشر المقالات الجديدة على هذا الموقع الرسمي.'),
'en/about/index.html':('The currently verified external profiles are Medium and Instagram, together with the public email in the contact section.','The listed external contact channels are Instagram and email. New articles are published on this official website.'),
'de/about/index.html':('Als externe Profile sind derzeit nur Medium und Instagram verifiziert; hinzu kommt die öffentlich angegebene E-Mail-Adresse.','Die aufgeführten externen Kontaktwege sind Instagram und E-Mail. Neue Artikel erscheinen auf dieser offiziellen Website.'),
'id/about/index.html':('Saluran eksternal yang saat ini telah dikonfirmasi hanya Medium dan Instagram, selain alamat surel yang tercantum di bagian kontak.','Saluran eksternal yang dicantumkan adalah Instagram dan alamat surel di bagian kontak. Artikel baru diterbitkan di situs resmi ini.')
}
counts=Counter()
for p in sorted(ROOT.rglob('*.html')):
    if '.git' in p.parts:continue
    rel=p.relative_to(ROOT).as_posix();old=get(p);s=old
    # Change only the explicit author account in sameAs; preserve other schema fields.
    s,n=re.subn(r'"https://medium\.com/@AhmedAlhafiz"\s*,\s*','',s);counts['schema_profile_refs']+=n
    if rel in copy:
        before,after=copy[rel];s=once(s,before,after,rel)
        pattern=r'<a\b(?=[^>]*\bhref="https://medium\.com/@AhmedAlhafiz")[^>]*>[\s\S]*?</a>'
        s,n=re.subn(pattern,'',s)
        assert n==2,(rel,n)
        counts['static_contact_links']+=n
    # Some older layouts retain a static footer contact fallback.
    pattern=r'<a\b(?=[^>]*\bhref="https://medium\.com/@AhmedAlhafiz")[^>]*>[\s\S]*?</a>'
    for m in list(re.finditer(pattern,s)):
        soup=BeautifulSoup(s,'html.parser')
        hits=soup.select('a[href="'+URL+'"]')
        assert hits and all(x.find_parent('footer') and not x.has_attr('data-support-unit') for x in hits),(rel,'unclassified anchor')
        s=once(s,m[0],'',rel);counts['legacy_contact_links']+=1
    def cover(m):
        original=m[0]
        assert original.count('class="zoom-hint"')==1,(rel,'unexpected cover')
        result,n=re.subn(r'<span class="zoom-hint">[\s\S]*?</span>','',original)
        assert n==1 and 'aria-label=' in result
        result=result.replace('data-open="fullcover"','data-open="fullcover" aria-haspopup="dialog" aria-controls="fullcover"',1)
        counts['covers']+=1
        return result
    s=re.sub(r'<button\b(?=[^>]*\bclass="displayCover")[^>]*>[\s\S]*?</button>',cover,s)
    assert URL.lower() not in s.lower(),(rel,'unclassified author account reference')
    if 'href="/a/style.css?v=13.2"' in s:
        s=once(s,'href="/a/style.css?v=13.2"','href="/a/style.css?v=13.4"',rel);counts['css_refs']+=1
    if 'src="/a/main.js"' in s:
        s=once(s,'src="/a/main.js"','src="/a/main.js?v=13.4"',rel);counts['js_refs']+=1
    if s!=old:
        before=BeautifulSoup(old,'html.parser');after=BeautifulSoup(s,'html.parser')
        for sel in ('img','link[rel=canonical]','link[rel=alternate]'):
            assert [str(x) for x in before.select(sel)]==[str(x) for x in after.select(sel)],(rel,sel)
        if before.select_one('main.reader .prosebody'):
            assert str(before.select_one('main.reader .prosebody'))==str(after.select_one('main.reader .prosebody')),(rel,'article text changed')
        put(p,s)
assert counts['covers']==12 and counts['static_contact_links']==8,counts
patch('a/main.js',"['Medium','https://medium.com/@AhmedAlhafiz'],",'')
patch('a/main.js','exposes all three','exposes both')
p='author.json';old=get(p)
s,n=re.subn(r'^[ \t]*"https://medium\.com/@AhmedAlhafiz",\n','',old,flags=re.M)
assert n==1
json.loads(s);put(p,s)
# Keep original cover files and the existing full-image dialog unchanged.
p='a/style.css';s=get(p)
s=s.replace('.readlink,.zoom-hint,.indexlink','.readlink,.indexlink')
s=re.sub(r'^\.zoom-hint[^\n]*\n','',s,flags=re.M)
s=re.sub(r'^\.displayCover \.zoom-hint[^\n]*\n','',s,flags=re.M)
s,n=re.subn(r'^\.book \.displayCover \.zoom-hint \{[\s\S]*?^\}\n^\.book \.displayCover:hover \.zoom-hint[^\n]*\n','',s,flags=re.M)
assert n==1
s+='''
/* V13.4 — the unadorned cover itself opens the full original image. */
.book button.displayCover {
  width:fit-content; max-width:100%; margin-inline:auto; padding:0;
  border:0; border-radius:0; background:none; cursor:zoom-in;
  line-height:0; -webkit-tap-highlight-color:transparent;
}
.book button.displayCover img {display:block;max-width:100%;object-fit:contain}
.book button.displayCover:focus-visible {outline:2px solid var(--gold);outline-offset:5px}
@media (hover:hover) and (pointer:fine) {
  .book button.displayCover:hover img {outline:1px solid var(--gold);outline-offset:2px}
}
'''
put(p,s)
patch('tools/entity_integrity.py','    "https://medium.com/@AhmedAlhafiz",\n','')
patch('tools/entity_integrity.py','the two verified public profiles','the remaining verified public profile')
patch('tools/entity_integrity.py','two verified public profiles, one machine-readable manifest','one verified public profile, one machine-readable manifest')
p='tools/rc2_ux_integrity.py'
patch(p,"'https://medium.com/@AhmedAlhafiz',",'')
patch(p,'len(contacts)==3','len(contacts)==2')
patch(p,'from book_synopsis_integrity import verify as verify_book_synopses','from book_synopsis_integrity import verify as verify_book_synopses\nfrom author_surface_integrity import verify as verify_author_surfaces')
patch(p,'    verify_book_synopses()','    verify_book_synopses()\n    verify_author_surfaces()')
p='tools/reviewed_content_integrity.py'
patch(p,'from book_synopsis_integrity import allowed_id_synopsis','from book_synopsis_integrity import allowed_id_synopsis\nfrom author_surface_integrity import approved_contact_change')
patch(p,"    assert old_units.keys() == new_units.keys(), (rel,'approved translation unit set drift')\n    for key, before in old_units.items():\n        after = new_units[key]\n        assert before == after or allowed_id_synopsis(rel,key,before,after), (rel,'approved translation unit drift',key)","    assert not (new_units.keys()-old_units.keys()), (rel,'unexpected new translation units')\n    for key, before in old_units.items():\n        after = new_units.get(key)\n        assert before == after or approved_contact_change(rel,key,before,after) or allowed_id_synopsis(rel,key,before,after), (rel,'approved translation unit drift',key)")
p='tools/content_parity_review.py'
patch(p,'from book_synopsis_integrity import allowed_id_synopsis','from book_synopsis_integrity import allowed_id_synopsis\nfrom author_surface_integrity import approved_contact_change')
patch(p,'            if key not in b:\n                issue("missing_unit"','            if key not in b:\n                if approved_contact_change(path,key,raw_text(node),None):\n                    COUNTS["author_approved_contact_withdrawals"] += 1\n                    continue\n                issue("missing_unit"')
patch(p,'            elif allowed_id_synopsis(path,key,before,after):','            elif approved_contact_change(path,key,before,after):\n                COUNTS["author_approved_contact_updates"] += 1\n            elif allowed_id_synopsis(path,key,before,after):')
p='.github/visual-review/verify_rc2.py'
patch(p,'"https://medium.com/@AhmedAlhafiz",','')
patch(p,"len(all_('footer .footer-channels a'))==3","len(all_('footer .footer-channels a'))==2")
patch(p,"    open_page(route);footer_geometry(route);image_geometry('main button.displayCover img');show('fullcover','main [data-open=fullcover]')","    open_page(route);footer_geometry(route);image_geometry('main button.displayCover img')\n    assert not all_('main button.displayCover .zoom-hint'),route\n    trigger=find('main button.displayCover');img=find('main button.displayCover img')\n    assert js(\"\"\"const b=arguments[0],i=arguments[1],r=b.getBoundingClientRect(),s=i.getBoundingClientRect();return b.textContent.trim()===''&&b.getAttribute('aria-label')&&Math.abs(r.width-s.width)<=2&&Math.abs(r.height-s.height)<=2&&getComputedStyle(b).cursor==='zoom-in'\"\"\",trigger,img),route\n    click(img)\n    wait.until(lambda _:js('return document.getElementById(\"fullcover\").open'))")
patch(p,"    wait.until(lambda _:not js('return document.querySelector(\"#fullcover\").open'))\n    if 'sirou-fi-alard' in route:","    wait.until(lambda _:not js('return document.querySelector(\"#fullcover\").open'))\n    trigger.send_keys(Keys.ENTER)\n    wait.until(lambda _:js('return document.getElementById(\"fullcover\").open'))\n    click(find('#fullcover [data-close]'))\n    wait.until(lambda _:not js('return document.getElementById(\"fullcover\").open'))\n    if 'sirou-fi-alard' in route:")
put('tools/author_surface_integrity.py',"#!/usr/bin/env python3\n\"\"\"Enforce author-directed removal of the Medium account from public surfaces.\"\"\"\nfrom pathlib import Path\nimport re\nimport json\nfrom bs4 import BeautifulSoup\nROOT=Path(__file__).resolve().parents[1]\nWITHDRAWN='https://medium.com/@AhmedAlhafiz'\nBEFORE='Saluran eksternal yang saat ini telah dikonfirmasi hanya Medium dan Instagram, selain alamat surel yang tercantum di bagian kontak.'\nAFTER='Saluran eksternal yang dicantumkan adalah Instagram dan alamat surel di bagian kontak. Artikel baru diterbitkan di situs resmi ini.'\ndef approved_contact_change(path,key,before,after):\n    if path!='id/about/index.html' or key[0]!='data-support-unit':return False\n    if key[1]=='A058':return before.strip()==BEFORE and after==AFTER\n    if key[1]=='A063':return re.sub(r'\\s+','',before)=='Medium@AhmedAlhafiz' and after is None\n    return False\ndef verify():\n    pages=0;covers=0\n    for p in ROOT.rglob('*.html'):\n        if '.git' in p.parts:continue\n        rel=p.relative_to(ROOT).as_posix()\n        raw=p.read_text(encoding='utf-8')\n        assert WITHDRAWN.lower() not in raw.lower(),(rel,'withdrawn account')\n        soup=BeautifulSoup(raw,'html.parser');pages+=1\n        for b in soup.select('button.displayCover'):\n            covers+=1\n            assert b.get('data-open')=='fullcover' and b.get('aria-label') and b.get('aria-haspopup')=='dialog',rel\n            assert not b.select('.zoom-hint') and not b.get_text(strip=True),rel\n            assert len(b.select('img.original-cover.single'))==1,rel\n            assert soup.select_one('dialog#fullcover img.original-cover.full'),rel\n        if rel in ('about/index.html','en/about/index.html','de/about/index.html','id/about/index.html'):\n            contacts=soup.select('#contact a.contact-channel')\n            assert len(contacts)==2 and all('medium' not in a['href'].lower() for a in contacts),rel\n    assert covers==12,covers\n    assert WITHDRAWN.lower() not in (ROOT/'a/main.js').read_text(encoding='utf-8').lower()\n    assert WITHDRAWN.lower() not in (ROOT/'author.json').read_text(encoding='utf-8').lower()\n    print('V13_4_AUTHOR_SURFACES',json.dumps({'html_pages':pages,'clickable_covers':covers,'profile_editions':4,'medium_promotional_links':0}),flush=True)\nif __name__=='__main__':verify()\n")
# Check for other public text assets advertising the account, without touching archival reports.
for p in sorted(ROOT.rglob('*')):
    if not p.is_file():continue
    rel=p.relative_to(ROOT);parts=rel.parts
    if parts[0] in {'.git','.github','tools','audit-reports','docs'} or p.suffix.lower() not in {'.json','.js','.xml','.txt','.html','.svg','.webmanifest'}:continue
    if URL.lower() in get(p).lower():raise AssertionError((str(rel),'unexpected public reference'))
p='HANDOFF.md'
put(p,'# 2026-12-25 — V13.4 direct cover opening and exclusive article publication\n\nAuthor directed removing the visible cover enlargement label while retaining click/tap and keyboard activation of the unchanged original-cover dialog on all 12 book pages. Withdrawn Medium from visible contacts/footer, official author structured data and public manifest; Instagram/email remain. Updated four language profile notes and the two exact affected Indonesian historical units only. All other article prose and cover assets remain unchanged. V13.3 published baseline '+BASE+' (702/702 browser tests; deployment 51787359809 succeeded). V13.4 candidate requires fresh verification. No external Medium account or existing Medium posts modified.\\n\\n'+get(p))
p='PROJECT_STATE.json';j=json.loads(get(p));j.update(branch='review/v13-4-20261225',head_sha=BASE,head_sha_semantics='Published V13.3 baseline; V13.4 needs fresh checks.',status='v13_4_candidate_verification_pending',updated_at='2026-12-25',current_task='Direct cover zoom and remove Medium promotional links.',next_action='Verify candidate and publish only after protected gates succeed.');j['v13_4_checkpoint']={'base':BASE,'scope':'12 clickable covers without visible enlargement strip; withdraw Medium promotional links and sameAs account; preserve Instagram/email, original assets and articles.','counts':dict(counts),'prior_release_verified':True};put(p,json.dumps(j,ensure_ascii=False,indent=2)+'\n')
subprocess.run(['python','tools/author_surface_integrity.py'],check=True)
subprocess.run(['python','-m','py_compile','tools/author_surface_integrity.py','tools/content_parity_review.py','tools/reviewed_content_integrity.py','.github/visual-review/verify_rc2.py'],check=True)
print('V13_4_GENERATED',json.dumps(counts),flush=True)
