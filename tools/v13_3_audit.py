#!/usr/bin/env python3
"""Read-only V13.3 audit: editorial candidates, public baseline, static risks.
This is not a comprehensive vulnerability scan, indexing report, or traffic report.
"""
import argparse,json,re
from collections import defaultdict,Counter
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from v13_1_editorial_link_review import collect,locale,report,ROOT

def editorial_graph():
    paths,inbound,_=collect()
    low=[p for p in sorted(paths) if len(inbound[p])<=1]
    outgoing=defaultdict(set)
    for t,sources in inbound.items():
        for s in sources:outgoing[s].add(t)
    docs={}
    for p in sorted(paths):
        soup=BeautifulSoup((ROOT/p.lstrip('/')/'index.html').read_text(encoding='utf-8'),'html.parser')
        main=soup.main
        cards=main.select('a.entry[href]')
        docs[p]={'title':main.h1.get_text(' ',strip=True),'cards':len(cards)}
    rows=[]
    for t in low:
        options=[s for s in sorted(outgoing[t]) if s!=t and t not in outgoing[s] and locale(s)==locale(t) and docs[s]['cards']<=4]
        options.sort(key=lambda s:(docs[s]['cards'], -len(inbound[s]),s))
        rows.append({'target':t,'title':docs[t]['title'],'inbound':sorted(inbound[t]),'reciprocal_candidates':[{'source':s,'title':docs[s]['title'],'cards':docs[s]['cards']} for s in options[:3]]})
    result={'pages':len(paths),'one_or_zero':len(low),'zero':sum(not inbound[t] for t in low),'with_reciprocal_candidates':sum(bool(x['reciprocal_candidates']) for x in rows),'rows':rows}
    print('V13_3_GRAPH_SUMMARY',json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False),flush=True)
    for row in rows:print('V13_3_GRAPH_TARGET',json.dumps(row,ensure_ascii=False),flush=True)
    return result

def static_review():
    findings=Counter();examples=defaultdict(list);pages=0
    def add(key,path):
        findings[key]+=1
        if len(examples[key])<8:examples[key].append(path)
    for p in sorted(ROOT.rglob('*.html')):
        if '.git' in p.parts:continue
        rel=p.relative_to(ROOT).as_posix()
        soup=BeautifulSoup(p.read_text(encoding='utf-8'),'html.parser');pages+=1
        for a in soup.select('a[href]'):
            href=a['href'].strip()
            if re.match(r'(?i)javascript:|data:text/html',href):add('executable_link_scheme',rel)
            if a.get('target')=='_blank' and not {'noopener','noreferrer'}.intersection(a.get('rel',[])):add('blank_without_explicit_noopener',rel)
        for tag in soup.select('script[src],link[rel=stylesheet][href],iframe[src],img[src]'):
            src=tag.get('src',tag.get('href',''))
            if src.startswith('http://'):add('insecure_subresource',rel)
            if tag.name=='script' and src.startswith(('https://','//')):add('remote_script_reference',rel)
        for tag in soup.find_all(True):
            if any(k.lower().startswith('on') for k in tag.attrs):add('inline_event_attribute',rel)
    result={'html_files':pages,'observations':dict(findings),'examples':dict(examples)}
    print('V13_3_STATIC_SECURITY',json.dumps(result,ensure_ascii=False),flush=True)
    return result

def fetch(path):
    url='https://ahmedalhafiz.com'+path
    try:
        req=Request(url,headers={'User-Agent':'AhmedAlhafiz-ReleaseVerification/13.3','Cache-Control':'no-cache','Accept-Encoding':'identity'})
        with urlopen(req,timeout=18) as r:
            raw=r.read(3_500_000);headers={k.lower():v for k,v in r.headers.items()}
            out={'path':path,'status':r.status,'bytes':len(raw),'https':r.url.startswith('https://'),'headers':{k:headers.get(k) for k in ('strict-transport-security','content-security-policy','x-content-type-options','referrer-policy','cache-control','content-encoding')}}
            if path.endswith('/'):
                soup=BeautifulSoup(raw,'html.parser')
                out.update(no_excerpt=not bool(soup.select('[data-open=passage],dialog#passage,.bookinfo figure,.opening .prologue blockquote')),versioned_style=bool(soup.select('link[href="/a/style.css?v=13.2"]')),hero_teaser=bool(soup.select('.hero-teaser')))
            if path=='/ads.txt':out['publisher_record']=bool(re.search(rb'google\.com,\s*pub-\d+,\s*DIRECT',raw))
            return out
    except Exception as e:return {'path':path,'error':str(e)[:250]}

def live():
    paths=['/','/en/','/de/','/id/']+[f'{prefix}/books/{slug}/' for prefix in ('','/en','/de') for slug in ('umm-abbas','sirou-fi-alard','kitab-al-kutub','juhayman')]+['/articles/hexagram-magic-seal-of-solomon-umm-abbas/','/en/articles/magic-with-personal-photo/','/de/articles/quran-science-method-evidence/','/id/articles/sihir-lewat-foto/','/robots.txt','/sitemap.xml','/ads.txt']
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(fetch,paths))
    print('V13_3_LIVE',json.dumps(rows,ensure_ascii=False),flush=True)
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result={'graph':editorial_graph(),'static_security':static_review()}
    if a.live:result['live']=live()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
