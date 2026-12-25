#!/usr/bin/env python3
"""Verify the document-level CSP for all canonical pages and the custom 404.

The meta policy is not an HTTP-header replacement: frame-ancestors, HSTS,
nosniff and Permissions-Policy require hosting/CDN configuration.
The Google allowlist is for consent-gated GA4 without ads. Review it before
introducing new integrations. No analytics or advertising traffic is sent here.
"""
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from xml.etree import ElementTree as ET
import argparse,html,json,re,subprocess
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://ahmedalhafiz.com'
POLICY="default-src 'self'; script-src 'self' https://www.googletagmanager.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://www.googletagmanager.com https://*.google-analytics.com; font-src 'self' data:; connect-src 'self' https://www.googletagmanager.com https://*.google-analytics.com https://*.google.com; worker-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-src 'none'; manifest-src 'self'; media-src 'self'"
REFERRER='strict-origin-when-cross-origin'
def pages():
    urls=[e.text for e in ET.parse(ROOT/'sitemap.xml').getroot().findall('{*}url/{*}loc')]
    assert len(urls)==len(set(urls)) and all(u.startswith(ORIGIN+'/') for u in urls)
    return [(ROOT/urlsplit(u).path.lstrip('/')/'index.html' if u.endswith('/') else ROOT/urlsplit(u).path.lstrip('/'),u) for u in urls]+[(ROOT/'404.html',ORIGIN+'/404.html')]
def local(value,url,allow_data=False):
    v=value.strip()
    if allow_data and v.lower().startswith('data:'):return True
    p=urlsplit(urljoin(url,v))
    return p.scheme=='https' and p.netloc=='ahmedalhafiz.com'
def inspect_page(page,url,require_policy=True):
    rel=page.relative_to(ROOT).as_posix()
    s=BeautifulSoup(page.read_text(encoding='utf-8'),'html.parser')
    assert s.head and s.body,(rel,'document structure')
    metas=[m for m in s.head.find_all('meta') if m.get('http-equiv','').lower()=='content-security-policy']
    refs=[m for m in s.head.find_all('meta') if m.get('name','').lower()=='referrer']
    if require_policy:
        assert len(metas)==1 and metas[0].get('content')==POLICY,(rel,'CSP missing or changed')
        assert len(refs)==1 and refs[0].get('content')==REFERRER,(rel,'referrer policy missing')
        tags=s.head.find_all(True,recursive=False)
        assert tags.index(metas[0])<min([i for i,t in enumerate(tags) if t.name in ('link','script','style')]+[len(tags)]),(rel,'CSP late in head')
    else:
        assert not metas and not refs,(rel,'existing policy requires manual review')
    assert not s.select('base,object,embed,iframe,frame'),(rel,'unsupported embedded content or base')
    for el in s.find_all(True):
        assert not any(k.lower().startswith('on') for k in el.attrs),(rel,'inline event handler')
    for el in s.select('script'):
        if el.get('src'):
            assert local(el['src'],url),(rel,'unexpected script origin',el['src'])
            assert not el.get_text(strip=True),(rel,'external script with inline body')
        else:
            assert el.get('type','').lower() in {'application/ld+json','application/json'},(rel,'inline executable script')
    for el in s.select('a[href]'):
        assert not re.match(r'\s*(?:javascript|vbscript):',el['href'],re.I),(rel,'executable link')
    for el in s.select('img[src],source[src],audio[src],video[src],video[poster]'):
        for attr in ('src','poster'):
            if el.has_attr(attr):
                assert local(el[attr],url,True),(rel,'unexpected media origin',attr)
    for el in s.select('[srcset]'):
        assert not re.search(r'(?:https?:)?//(?!ahmedalhafiz\.com/)',el['srcset'],re.I),(rel,'external srcset')
    for el in s.select('link[href]'):
        if any(x in (el.get('rel') or []) for x in ('stylesheet','preload','modulepreload','icon','apple-touch-icon','manifest')):
            assert local(el['href'],url,True),(rel,'unexpected resource origin')
    for el in s.select('form[action]'):
        assert local(el['action'],url),(rel,'external form action')
    return len(s.select('script[src]'))
def verify():
    rows=pages()
    scripts=sum(inspect_page(p,u) for p,u in rows)
    # The document CSS includes inline styles and local fonts. Check the two
    # actually shared stylesheets, not unused archived style experiments.
    for p in (ROOT/'a/style.css',ROOT/'assets/editorial-authority-v2.css'):
        raw=p.read_text(encoding='utf-8')
        assert not re.search(r'''(?:url\(\s*["']?|@import\s+["'])(?:https?:)?//''',raw,re.I),(p.name,'external CSS resource')
    assert "'unsafe-inline'" not in POLICY.split('script-src ',1)[1].split(';',1)[0]
    assert "'unsafe-eval'" not in POLICY
    print('DOCUMENT_SECURITY_POLICY',json.dumps({'canonical_pages':len(rows)-1,'custom_404':1,'pages_with_policy':len(rows),'local_script_references':scripts,'unexpected_resource_origins':0}),flush=True)
def verify_delta(base):
    assert re.fullmatch(r'[0-9a-f]{40}',base)
    added='<meta http-equiv="Content-Security-Policy" content="'+html.escape(POLICY,quote=True)+'"><meta name="referrer" content="'+REFERRER+'">'
    rows=pages()
    for p,url in rows:
        rel=p.relative_to(ROOT).as_posix()
        before=subprocess.check_output(['git','show',base+':'+rel],cwd=ROOT).decode()
        match=list(re.finditer(r'<meta\s+charset=["\']?utf-8["\']?\s*/?>',before,re.I))
        assert len(match)==1,(rel,'base charset')
        m=match[0]
        expected=before[:m.end()]+added+before[m.end():]
        for name in ('analytics-ga4-28.js','analytics-indonesia-pilot.js'):
            expected=re.sub(r'(/assets/'+re.escape(name)+r')(?:\?[^"\']*)?(?=["\'])',r'\1?v=13.6',expected)
        assert p.read_text(encoding='utf-8')==expected,(rel,'unapproved HTML delta')
    print('DOCUMENT_SECURITY_DELTA',json.dumps({'exact_authorized_page_deltas':len(rows),'unapproved_page_deltas':0}),flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base')
    args=parser.parse_args()
    verify()
    if args.base:verify_delta(args.base)

