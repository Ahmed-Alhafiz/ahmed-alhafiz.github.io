#!/usr/bin/env python3
"""Read-only live release audit, with bounded concurrency and no traffic-generating analytics."""
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree as ET
from collections import Counter
import hashlib,json,time,sys
from bs4 import BeautifulSoup
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'tools'))
from no_book_excerpts import fingerprint_matches
from document_security_integrity import POLICY,REFERRER
ORIGIN='https://ahmedalhafiz.com'
BASE='359bf25cff2b33da10268b1bdb52e14812c04aee'
UA='AhmedAlhafiz-ReleaseVerification/13.6'
HEADERS=('strict-transport-security','content-security-policy','x-content-type-options','referrer-policy','x-frame-options','permissions-policy','cache-control','content-type')
def fetch(url,limit=4_000_000):
    req=Request(url,headers={'User-Agent':UA,'Cache-Control':'no-cache','Accept-Encoding':'identity'})
    try:
        with urlopen(req,timeout=22) as r:
            return r.status,r.url,dict((k.lower(),v) for k,v in r.headers.items()),r.read(limit)
    except HTTPError as e:return e.code,e.url,dict((k.lower(),v) for k,v in e.headers.items()),e.read(limit)
def fetch_retry(url):
    for i in range(2):
        try:
            result=fetch(url)
            if result[0] not in (429,500,502,503,504) or i:return result
        except (URLError,TimeoutError,OSError) as exc:
            if i:raise
        time.sleep(1.5)
def check(url):
    path=urlsplit(url).path
    file=ROOT/path.lstrip('/')/'index.html' if path.endswith('/') else ROOT/path.lstrip('/')
    out={'path':path}
    try:
        status,final,h,body=fetch_retry(url)
        out.update(status=status,final=final,bytes=len(body))
        if status!=200:return out
        soup=BeautifulSoup(body,'html.parser')
        canonical=soup.select_one('link[rel=canonical]')
        local=BeautifulSoup(file.read_bytes(),'html.parser')
        out['canonical_match']=bool(canonical and canonical.get('href')==url)
        out['language_match']=bool(soup.html and local.html and soup.html.get('lang')==local.html.get('lang'))
        out['raw_equal']=hashlib.sha256(body).digest()==hashlib.sha256(file.read_bytes()).digest()
        out['main_equal']=str(soup.main)==str(local.main)
        out['no_excerpt']=not bool(soup.select('[data-open=passage],dialog#passage,.bookinfo figure,.opening .prologue blockquote'))
        out['no_medium']='medium.com/@ahmedalhafiz' not in body.decode('utf-8','replace').lower()
        out['no_excerpt_hash']=not bool(fingerprint_matches(soup.get_text(' ',strip=True)))
        out['versioned_js']=bool(soup.select('script[src="/a/main.js?v=13.4"]'))
        out['versioned_css']=bool(soup.select('link[href="/a/style.css?v=13.4"]'))
        policies=[m for m in soup.head.find_all('meta') if m.get('http-equiv','').lower()=='content-security-policy'] if soup.head else []
        refs=[m for m in soup.head.find_all('meta') if m.get('name','').lower()=='referrer'] if soup.head else []
        out['policy_match']=len(policies)==1 and policies[0].get('content')==POLICY
        out['referrer_match']=len(refs)==1 and refs[0].get('content')==REFERRER
        loader='analytics-indonesia-pilot.js' if path.startswith('/id/') else 'analytics-ga4-28.js'
        out['analytics_version_match']=len(soup.select('script[src="/assets/'+loader+'?v=13.6"][defer]'))==1
        out['cover_count']=len(soup.select('button.displayCover'))
        if local.select_one('button.displayCover'):
            b=soup.select_one('button.displayCover')
            out['cover_ok']=bool(b and b.select_one('img') and not b.select('.zoom-hint') and not b.get_text(strip=True) and soup.select_one('dialog#fullcover'))
        if path in ('/','/en/','/de/','/id/'):
            out['hero_ok']=bool(soup.select_one('.hero-teaser'))
            out['headers']={k:h.get(k) for k in HEADERS}
    except Exception as e:out['error']=type(e).__name__+': '+str(e)[:150]
    return out
def asset(path):
    try:
        status,final,h,body=fetch_retry(ORIGIN+path)
        file=ROOT/urlsplit(path).path.lstrip('/')
        return {'path':path,'status':status,'bytes':len(body),'source_equal':file.is_file() and hashlib.sha256(body).digest()==hashlib.sha256(file.read_bytes()).digest(),'content_type':h.get('content-type')}
    except Exception as e:return {'path':path,'error':str(e)[:120]}
urls=[e.text for e in ET.parse(ROOT/'sitemap.xml').getroot().findall('{*}url/{*}loc')]
assert len(urls)==len(set(urls))==307 and all(u.startswith(ORIGIN+'/') for u in urls)
with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(check,urls))
bad=[r for r in rows if r.get('status')!=200 or r.get('final')!=ORIGIN+r['path'] or any(not r.get(k) for k in ('canonical_match','language_match','raw_equal','main_equal','no_excerpt','no_medium','no_excerpt_hash','versioned_js','versioned_css','policy_match','referrer_match','analytics_version_match')) or r.get('cover_ok') is False or r.get('hero_ok') is False]
summary={'release':BASE,'sitemap_urls':len(urls),'http200':sum(r.get('status')==200 for r in rows),'canonical_match':sum(r.get('canonical_match',False) for r in rows),'language_match':sum(r.get('language_match',False) for r in rows),'raw_equal':sum(r.get('raw_equal',False) for r in rows),'main_equal':sum(r.get('main_equal',False) for r in rows),'no_excerpt':sum(r.get('no_excerpt',False) for r in rows),'no_excerpt_hash':sum(r.get('no_excerpt_hash',False) for r in rows),'no_medium':sum(r.get('no_medium',False) for r in rows),'versioned_js':sum(r.get('versioned_js',False) for r in rows),'versioned_css':sum(r.get('versioned_css',False) for r in rows),'covers_ok':sum(r.get('cover_ok',False) for r in rows),'homes_ok':sum(r.get('hero_ok',False) for r in rows),'issues':len(bad)}
summary.update({k:sum(r.get(k,False) for r in rows) for k in ('policy_match','referrer_match','analytics_version_match')})
print('LIVE_SUMMARY',json.dumps(summary),flush=True)
for r in bad:print('LIVE_ISSUE',json.dumps(r,ensure_ascii=False),flush=True)
for r in rows:
    if 'headers' in r:print('LIVE_HEADERS',json.dumps({'path':r['path'],'headers':r['headers']}),flush=True)
assets=['/a/main.js','/a/style.css','/a/search-worker.js','/author.json','/robots.txt','/sitemap.xml','/ads.txt','/search-ar.json','/search-en.json','/search-de.json','/search-id.json','/assets/analytics-ga4-28.js?v=13.6','/assets/analytics-indonesia-pilot.js?v=13.6']
with ThreadPoolExecutor(max_workers=3) as pool:asset_rows=list(pool.map(asset,assets))
print('LIVE_ASSETS',json.dumps(asset_rows),flush=True)
internal=['/HANDOFF.md','/HANDOFF.html','/PROJECT_STATE.json','/PROJECT_CONSTITUTION.md','/PROJECT_CONSTITUTION.html','/AGENTS.md','/AGENTS.html','/tools/no_book_excerpts.py','/tools/gsc-relay/Code.gs','/.github/drafts/TEACHING_NAMES_ARABIC_DRAFT_01_QURANIC_UNIT.md']
# Report access status only; never print internal file contents.
probes=[]
for path in internal:
    try:
        status,final,h,body=fetch_retry(ORIGIN+path)
        probes.append({'path':path,'status':status,'bytes':len(body),'content_type':h.get('content-type')})
    except Exception as e:probes.append({'path':path,'error':str(e)[:120]})
print('LIVE_INTERNAL_ACCESS',json.dumps(probes),flush=True)
print('LIVE_BOUNDARY_SUMMARY',json.dumps({'tested_internal_urls':len(probes),'not_found':sum(p.get('status')==404 for p in probes),'publicly_accessible':sum(p.get('status')==200 for p in probes),'other':sum(p.get('status') not in (200,404) for p in probes)}),flush=True)
try:
    status,final,h,body=fetch('http://ahmedalhafiz.com/')
    print('LIVE_HTTPS',json.dumps({'status':status,'final':final,'https':final.startswith('https://')}),flush=True)
except Exception as e:print('LIVE_HTTPS_ERROR',str(e)[:150],flush=True)
try:
    code,final,h,body=fetch(ORIGIN+'/release-verification-404-v136-not-a-real-page/')
    soup=BeautifulSoup(body,'html.parser')
    meta=soup.select_one('meta[http-equiv="Content-Security-Policy"]')
    custom404={'status':code,'policy_match':bool(meta and meta.get('content')==POLICY),'source_equal':hashlib.sha256(body).digest()==hashlib.sha256((ROOT/'404.html').read_bytes()).digest()}
    print('LIVE_404_POLICY',json.dumps(custom404),flush=True)
except Exception as e:
    custom404={'error':str(e)[:120]}
    print('LIVE_404_POLICY',json.dumps(custom404),flush=True)
Path('/tmp/alhafiz-live-audit.json').write_text(json.dumps({'summary':summary,'issues':bad,'pages':rows,'assets':asset_rows,'internal':probes,'custom404':custom404},ensure_ascii=False,indent=2))
# Observations are recorded even on failure. Browser tests still run.
