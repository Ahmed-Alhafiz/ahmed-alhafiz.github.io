#!/usr/bin/env python3
"""Enforce author-directed removal of the Medium account from public surfaces."""
from pathlib import Path
import re
import json
from bs4 import BeautifulSoup
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
WITHDRAWN='https://medium.com/@AhmedAlhafiz'
BEFORE='Saluran eksternal yang saat ini telah dikonfirmasi hanya Medium dan Instagram, selain alamat surel yang tercantum di bagian kontak.'
AFTER='Saluran eksternal yang dicantumkan adalah Instagram dan alamat surel di bagian kontak. Artikel baru diterbitkan di situs resmi ini.'
def approved_contact_change(path,key,before,after):
    if key[0]!='data-support-unit':return False
    if path=='id/privacy/index.html':
        # Two exact substitutions in the pinned Indonesian edition only.
        revisions={
            'P004':('Pembaruan terakhir: 3 Oktober 2026.', 'Pembaruan terakhir: 26 Desember 2026.'),
            'P023':('seperti Medium, Instagram, dan sumber riset', 'seperti Instagram, situs penerbit, dan sumber riset'),
        }
        if key[1] not in revisions:return False
        old,new=revisions[key[1]]
        return before.count(old)==1 and after==before.replace(old,new)
    if path!='id/about/index.html':return False
    if key[1]=='A058':return before.strip()==BEFORE and after==AFTER
    if key[1]=='A063':return re.sub(r'\s+','',before)=='Medium@AhmedAlhafiz' and after is None
    return False
def verify():
    pages=0;covers=0
    for p in ROOT.rglob('*.html'):
        if '.git' in p.parts:continue
        rel=p.relative_to(ROOT).as_posix()
        raw=p.read_text(encoding='utf-8')
        assert WITHDRAWN.lower() not in raw.lower(),(rel,'withdrawn account')
        soup=BeautifulSoup(raw,'html.parser');pages+=1
        # The previous account-only guard missed legacy /p/ publication links.
        # Preserve third-party citations in reading bodies; reject promotional
        # Medium links on the author/catalogue surfaces and shared chrome.
        segments=rel.split('/')
        if segments[0] in ('en','de','id'):segments=segments[1:]
        if segments==['privacy','index.html']:
            assert 'Medium' not in soup.main.get_text(),(rel,'obsolete external service example')
            assert len(soup.main.select('button[data-analytics-consent-reset]'))==1,(rel,'consent control')
        author_surface=segments[0] in ('index.html','books','about')
        for link in soup.select('a[href]'):
            dest=urlsplit(link['href'])
            host=(dest.hostname or '').lower()
            if host=='medium.com' or host.endswith('.medium.com'):
                known_post=any(part in dest.path.lower() for part in ('608ac4cd2f13','a5f7a0d56f4a'))
                chrome=link.find_parent(['header','footer','nav']) is not None
                assert not (author_surface or known_post or chrome),(rel,'withdrawn Medium promotional link')
        for b in soup.select('button.displayCover'):
            covers+=1
            assert b.get('data-open')=='fullcover' and b.get('aria-label') and b.get('aria-haspopup')=='dialog',rel
            assert not b.select('.zoom-hint') and not b.get_text(strip=True),rel
            assert len(b.select('img.original-cover.single'))==1,rel
            assert soup.select_one('dialog#fullcover img.original-cover.full'),rel
        if rel in ('about/index.html','en/about/index.html','de/about/index.html','id/about/index.html'):
            contacts=soup.select('#contact a.contact-channel')
            assert len(contacts)==2 and all('medium' not in a['href'].lower() for a in contacts),rel
    assert covers==12,covers
    assert WITHDRAWN.lower() not in (ROOT/'a/main.js').read_text(encoding='utf-8').lower()
    assert WITHDRAWN.lower() not in (ROOT/'author.json').read_text(encoding='utf-8').lower()
    print('V13_4_AUTHOR_SURFACES',json.dumps({'html_pages':pages,'clickable_covers':covers,'profile_editions':4,'medium_promotional_links':0}),flush=True)
if __name__=='__main__':verify()
