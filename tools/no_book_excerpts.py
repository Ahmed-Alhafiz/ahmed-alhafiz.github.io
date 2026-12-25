#!/usr/bin/env python3
"""Prevent manuscript excerpts from returning to the public HTML or text assets.

Fingerprints record normalized word sequences, never the manuscript itself.
The audit preserves independent research prose, religious/source quotations
and article-search snippets. Historical Git commits and external caches are
not altered or claimed erased.
"""
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata
from collections import defaultdict
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
FINGERPRINTS = [(9, 'a1bd5748dd5f8bfb39e2c665982e087dc16fd675dbe9b4b12054dd10e4c8fe99', '9e837ef5c505d3f050ad5643775312349be618f0317eb2fecb53fd0a13dbfb89'), (9, 'd4d5457fbaff75540228b73346c252464a72baf3a3c35b43da9c25cd317d5aea', 'db97a9175c956be7fa1aef6f241d756fbad14149e6b5156591c427a948b2ace0'), (16, '8028fc6637389d4ce90bb0dc380ec286b1943b12b1c61999a77a26c2129e0b64', '2f333b54705929645df2dad60495a61cebc0b3b5904cabb1dccc15a8b6bc1167'), (17, '19a0cb04fa52d6a49fb6cfb51957466cd1abdd5e2233e2dbaa2e1b4893337fd9', 'f57f721ce324d7afe31fff9e9bc51cd245e8398e7835a6fab49c647538e570a5'), (17, '57ec74e7dc2c284bda88220b691f23af20d85bc5afd7e3cb121bc239acd31a67', 'fde0c6c64a4de0efb51cf5b9d6d12289bb6e8d7791b71e49e897b4a266912195'), (21, 'f8639d283ace6112fd360ebf7b2604bcdc14b5eb9da6e9a00d5dcf1d0f9610cc', '559064061a088ed2e3a287fa81870ec2fcfec8c1901ab18210248f309aae390e'), (24, '554c153965a02c2900d2e2514e53de3da567c6e30899a899be5a4a70349d8487', '96f69f2ff2a55451c7c28b4fcde097d5632f99aeed4daca37f19e8fcda8dd9fb'), (26, '2f6f826b1e47b258ab269dd04b02ff8916a66fd51e5dee26fb278b83aec510a1', '99c3ad9a570f98d26e31d77baf1bd9d4fc886933bca6f4a4d7a1b819fc441611'), (27, '095996b6f1453214bd27c4a951c69d70da688eef26233e499de891bf655540d4', '5a202649537d4ab9f1e5ad71a286b553f3aa76618f756efe1cdba588d7f04b14')]
SELECTOR = '[data-open="passage"], dialog#passage, [id="passage-label"], a[href="#passage"]'
BOOK_PAGE = re.compile(r'^(?:(?:en|de)/)?books/(?:umm-abbas|sirou-fi-alard|kitab-al-kutub|juhayman)/index\.html$')
TEXT_EXTENSIONS = {'.html','.json','.js','.cjs','.xml','.md','.txt','.svg','.webmanifest','.css','.py','.yml','.yaml'}

def words(text):
    text = unicodedata.normalize("NFKC", html.unescape(text))
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn').casefold()
    return re.findall(r'[^\W_]+', text, flags=re.UNICODE)

def digest(tokens):
    return hashlib.sha256(' '.join(tokens).encode('utf-8')).hexdigest()

def extract_text(path, raw):
    if path.suffix.lower() in {'.html','.xml','.svg'}:
        return BeautifulSoup(raw, 'html.parser').get_text(' ',strip=True)
    # Search/metadata assets may escape Unicode.
    return re.sub(r'\\u([0-9a-fA-F]{4})',lambda m: chr(int(m[1],16)),raw)

def fingerprint_matches(text):
    tokens = words(text)
    by_prefix = defaultdict(dict)
    for count,prefix,full in FINGERPRINTS:
        by_prefix[min(7,count)].setdefault(prefix,[]).append((count,full))
    matches=set()
    for prefix_len, lookup in by_prefix.items():
        for i in range(len(tokens)-prefix_len+1):
            h=digest(tokens[i:i+prefix_len])
            for count,full in lookup.get(h,()):
                if i+count<=len(tokens) and digest(tokens[i:i+count])==full:
                    matches.add(full)
    return matches

def verify(root=ROOT, scan_history_documents=True):
    paths = sorted(p for p in root.rglob('*.html') if '.git' not in p.parts)
    errors=[]
    count=0
    for path in paths:
        rel=path.relative_to(root).as_posix()
        page=BeautifulSoup(path.read_text(encoding='utf-8'),'html.parser')
        if page.select(SELECTOR):
            errors.append((rel,'excerpt UI or dialog'))
        if BOOK_PAGE.fullmatch(rel):
            count+=1
            if page.select('.bookinfo figure') or not page.select_one('.bookacts a[href]') or not page.select_one('dialog#fullcover'):
                errors.append((rel,'book quote or lost actions/cover'))
        if rel in {'index.html','en/index.html','de/index.html','id/index.html'}:
            if page.select('.opening .prologue blockquote') or not page.select_one('.opening .hero-teaser') or not page.select_one('.heroacts a.novel-link'):
                errors.append((rel,'homepage quote or missing teaser/link'))
    assert count==12, count
    scanned=0
    pdfs=0
    # Current working-tree text only, not immutable Git history. Include docs
    # and search assets, but skip .git, binary files and dependency caches.
    for path in sorted(root.rglob('*')):
        if not path.is_file() or any(x in {'.git','__pycache__','node_modules','.venv'} for x in path.relative_to(root).parts):
            continue
        rel=path.relative_to(root).as_posix()
        suffix=path.suffix.lower()
        if suffix=='.pdf':
            if shutil.which('pdftotext'):
                raw=subprocess.run(['pdftotext','-layout',str(path),'-'],check=True,capture_output=True,text=True).stdout
            else:
                try:
                    from pypdf import PdfReader
                except ImportError as exc:
                    raise RuntimeError("PDF text audit requires pdftotext or pypdf") from exc
                raw='\n'.join(page.extract_text() or '' for page in PdfReader(path).pages)
            pdfs+=1
            if len(words(raw))<30:
                errors.append((rel,'PDF text extraction insufficient'))
        elif suffix in TEXT_EXTENSIONS:
            # Tests and internal governance are also scanned for literal copies,
            # without changing prior historical records automatically.
            try: raw=path.read_text(encoding='utf-8')
            except UnicodeDecodeError: continue
            raw=extract_text(path,raw)
            scanned+=1
        else:
            continue
        hits=fingerprint_matches(raw)
        if hits:
            errors.append((rel,'known manuscript sequence',len(hits)))
    print('NO_BOOK_EXCERPTS',json.dumps({'html_pages':len(paths),'book_pages':count,'text_files':scanned,'pdf_files':pdfs,'fingerprints':len(FINGERPRINTS),'issues':errors},ensure_ascii=False),flush=True)
    if errors:
        raise AssertionError('Known excerpts or broken book UI remain; see file names in report.')

if __name__=='__main__':
    verify()
