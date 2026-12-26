#!/usr/bin/env python3
"""Repository-wide audit for Ahmed Alhafiz's static author and research site.

Standard-library only. The audit checks parseability, canonical/sitemap coverage,
internal links, accessibility basics, language alternates, structured data,
feed/manifest integrity, and publication-safety rules for forthcoming books.
"""
from __future__ import annotations
import argparse, json, re, struct, sys, xml.etree.ElementTree as ET
from datetime import datetime
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE='https://ahmedalhafiz.com'
EXCLUDED={'404.html'}
VOID_TAGS={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
DECORATIVE_ART=re.compile(r'/a/(?:[2-9]|10|11)\.webp\Z')
ENTRY_ART=re.compile(r'/a/(?:101|102|105|106|108|109|110|111|112|113|115|116|117|118|119|120|122|123|124|125|126|129|130|131|132|133|134|135|136|137|138|140|142|144|146|148|149|150|151|152|153|154|155|156|157|201|202|203|204)\.webp\Z')

@dataclass
class Page:
    path:Path
    lang:str=''; direction:str=''; title:str=''; description:str=''; robots:str=''; canonical:str=''
    h1:int=0; hrefs:list[str]=field(default_factory=list); images:list[dict]=field(default_factory=list)
    scripts:list[dict]=field(default_factory=list)
    jsonld_raw:list[str]=field(default_factory=list); alternates:dict[str,str]=field(default_factory=dict)
    blank_rel_errors:int=0; heading_errors:int=0; text:list[str]=field(default_factory=list)
    og_title:str=''; og_description:str=''; og_url:str=''

class Parser(HTMLParser):
    def __init__(self,path:Path):
        super().__init__(convert_charrefs=True); self.p=Page(path); self.title_on=False; self.json_on=False; self.buf=[]; self.ignore=0; self.heading_stack=[]; self.elements=[]
    def attrs(self,a): return {k.lower():(v or '') for k,v in a}
    def handle_starttag(self,tag,attrs):
        tag=tag.lower(); a=self.attrs(attrs)
        parent=self.elements[-1] if self.elements else None
        if tag not in VOID_TAGS:
            self.elements.append({'tag':tag,'attrs':a,'thumbs':[],'has_heading':False})
        if tag=='html': self.p.lang=a.get('lang',''); self.p.direction=a.get('dir','')
        elif tag=='title': self.title_on=True
        elif tag=='meta':
            if a.get('name','').lower()=='description': self.p.description=a.get('content','').strip()
            if a.get('name','').lower()=='robots': self.p.robots=a.get('content','').lower()
            if a.get('property','').lower()=='og:title': self.p.og_title=a.get('content','').strip()
            if a.get('property','').lower()=='og:description': self.p.og_description=a.get('content','').strip()
            if a.get('property','').lower()=='og:url': self.p.og_url=a.get('content','').strip()
        elif tag=='link':
            rel=set(a.get('rel','').lower().split())
            if 'canonical' in rel: self.p.canonical=a.get('href','').strip()
            if 'alternate' in rel and a.get('hreflang'): self.p.alternates[a['hreflang'].lower()]=a.get('href','').strip()
        elif tag in {'h1','h2','h3','h4','h5','h6'}:
            if tag=='h1':self.p.h1+=1
            self.heading_stack.append(tag)
        elif tag=='a':
            if a.get('href'): self.p.hrefs.append(a['href'].strip())
            if a.get('target','').lower()=='_blank' and 'noopener' not in set(a.get('rel','').lower().split()): self.p.blank_rel_errors+=1
        elif tag=='img':
            self.p.images.append(a)
            if a.get('alt')=='' and parent and (DECORATIVE_ART.fullmatch(a.get('src','')) or (parent['tag']=='a' and ENTRY_ART.fullmatch(a.get('src','')))):
                classes=set(parent['attrs'].get('class','').split())
                # Only the known non-informational reader strip is decorative.
                if parent['tag']=='div' and 'strip' in classes and any(e['tag']=='main' and 'reader' in e['attrs'].get('class','').split() for e in self.elements[:-1]):
                    a['_decorative_ok']=True
                # The thumbnail is redundant only when the surrounding entry
                # anchor actually has a visible textual heading.
                elif parent['tag']=='a' and 'entry' in classes and 'thumb' in a.get('class','').split() and parent['attrs'].get('href'):
                    parent['thumbs'].append(a)
        elif tag=='script':
            self.p.scripts.append(a)
            if a.get('type','').lower()=='application/ld+json': self.json_on=True; self.buf=[]
            else: self.ignore+=1
        elif tag in {'style','noscript'}: self.ignore+=1
    def handle_endtag(self,tag):
        tag=tag.lower()
        for i in range(len(self.elements)-1,-1,-1):
            if self.elements[i]['tag']==tag:
                for frame in self.elements[i:]:
                    if frame['has_heading']:
                        for image in frame['thumbs']: image['_decorative_ok']=True
                del self.elements[i:]
                break
        if tag=='title': self.title_on=False
        elif tag in {'h1','h2','h3','h4','h5','h6'}:
            if not self.heading_stack or self.heading_stack.pop()!=tag:self.p.heading_errors+=1
        elif tag=='script' and self.json_on:
            raw=''.join(self.buf).strip(); self.json_on=False; self.buf=[]
            if raw:self.p.jsonld_raw.append(raw)
        elif tag in {'script','style','noscript'} and self.ignore:self.ignore-=1
    def handle_data(self,data):
        if data.strip() and not self.ignore and not self.json_on:
            if any(e['tag']=='h3' for e in self.elements):
                for frame in reversed(self.elements):
                    if frame['tag']=='a':
                        frame['has_heading']=True
                        break
        if self.title_on:self.p.title+=data
        if self.json_on:self.buf.append(data)
        elif not self.ignore and data.strip():self.p.text.append(data.strip())

def parse(path:Path)->Page:
    q=Parser(path); q.feed(path.read_text(encoding='utf-8')); q.close(); q.p.heading_errors+=len(q.heading_stack); q.p.title=re.sub(r'\s+',' ',q.p.title).strip()
    for raw in q.p.jsonld_raw: json.loads(raw)
    return q.p

DATE_MODIFIED_TYPES={'WebPage','ProfilePage','CollectionPage','Article','ScholarlyArticle'}

def iter_jsonld_nodes(value):
    if isinstance(value,dict):
        yield value
        for child in value.values():yield from iter_jsonld_nodes(child)
    elif isinstance(value,list):
        for child in value:yield from iter_jsonld_nodes(child)

def canonical_modified_dates(page:Page,canonical:str)->set[str]:
    dates=set()
    for raw in page.jsonld_raw:
        for node in iter_jsonld_nodes(json.loads(raw)):
            if not isinstance(node,dict):continue
            typ=node.get('@type')
            typed=bool(DATE_MODIFIED_TYPES.intersection(typ)) if isinstance(typ,list) else typ in DATE_MODIFIED_TYPES
            if not typed or node.get('url')!=canonical:continue
            value=node.get('dateModified')
            if isinstance(value,str) and value:dates.add(value[:10])
    return dates

def expected(root:Path,path:Path)->str|None:
    rel=path.relative_to(root).as_posix()
    if rel in EXCLUDED or path.name.startswith('google'): return None
    if rel=='index.html':return BASE+'/'
    if path.name=='index.html':return BASE+'/'+path.parent.relative_to(root).as_posix().strip('/')+'/'
    return BASE+'/'+rel

def target(root:Path,page:Path,href:str)->Path|None:
    u=urlsplit(href)
    if u.scheme or u.netloc or href.startswith(('mailto:','tel:','javascript:','data:','#')):return None
    raw=unquote(u.path)
    if not raw:return None
    p=(root/raw.lstrip('/')) if raw.startswith('/') else (page.parent/raw)
    if raw.endswith('/') or p.is_dir():p=p/'index.html'
    return p.resolve()

def site_path(root:Path,url:str)->Path|None:
    u=urlsplit(url)
    if f'{u.scheme}://{u.netloc}'!=BASE:return None
    rel=unquote(u.path).lstrip('/')
    if not rel:return root/'index.html'
    p=root/rel
    if u.path.endswith('/'):p=p/'index.html'
    return p

def main()->int:
    ap=argparse.ArgumentParser(); ap.add_argument('--root',default=str(Path(__file__).resolve().parents[1])); ap.add_argument('--partial',action='store_true'); args=ap.parse_args()
    root=Path(args.root).resolve(); errors=[]; warnings=[]; pages={}; canonical_map={}; title_map={}; description_map={}
    htmls=sorted(p for p in root.rglob('*.html') if '.git' not in p.parts and p.relative_to(root).as_posix() not in EXCLUDED and not p.name.startswith('google'))
    for p in htmls:
        rel=p.relative_to(root)
        try:q=parse(p)
        except Exception as e:errors.append(f'{rel}: parse failure: {e}');continue
        pages[p.resolve()]=q; exp=expected(root,p)
        if not q.lang:errors.append(f'{rel}: missing html lang')
        if q.lang=='ar' and q.direction!='rtl':errors.append(f'{rel}: Arabic page missing dir=rtl')
        if q.lang=='en' and q.direction not in {'ltr',''}:errors.append(f'{rel}: English page has invalid direction')
        if not q.title:errors.append(f'{rel}: missing title')
        elif not 20<=len(q.title)<=70:warnings.append(f'{rel}: title length {len(q.title)}')
        if not q.description:errors.append(f'{rel}: missing description')
        elif not 65<=len(q.description)<=160:warnings.append(f'{rel}: description length {len(q.description)}')
        if not q.og_title or not q.og_description:errors.append(f'{rel}: Open Graph title/description missing')
        if q.title:title_map.setdefault(q.title,[]).append(rel)
        if q.description:description_map.setdefault(q.description,[]).append(rel)
        if q.h1!=1:errors.append(f'{rel}: expected one H1, found {q.h1}')
        if q.heading_errors:errors.append(f'{rel}: malformed heading markup')
        if 'index' not in q.robots:errors.append(f'{rel}: robots does not explicitly allow indexing')
        if not q.canonical:errors.append(f'{rel}: missing canonical')
        elif exp and q.canonical!=exp:errors.append(f'{rel}: canonical mismatch {q.canonical} != {exp}')
        if q.og_url!=q.canonical:errors.append(f'{rel}: og:url mismatch {q.og_url!r} != {q.canonical!r}')
        if q.canonical in canonical_map and canonical_map[q.canonical]!=p:errors.append(f'{rel}: duplicate canonical with {canonical_map[q.canonical].relative_to(root)}')
        canonical_map[q.canonical]=p
        if not q.jsonld_raw:errors.append(f'{rel}: missing JSON-LD')
        # Schema.org mainContentOfPage expects a WebPageElement, not an Article.
        # Article↔page relationships belong on mainEntity / mainEntityOfPage.
        for raw in q.jsonld_raw:
            data=json.loads(raw)
            for node in iter_jsonld_nodes(data):
                if not isinstance(node,dict):continue
                if '' in node:
                    errors.append(f'{rel}: structured data contains an empty property name')
                typ=node.get('@type')
                node_types=set(typ) if isinstance(typ,list) else {typ}
                if 'Article' in node_types and not node.get('image'):
                    errors.append(f'{rel}: Article structured data missing image')
                value=node.get('mainContentOfPage')
                target_id=value.get('@id') if isinstance(value,dict) else value if isinstance(value,str) else ''
                if isinstance(target_id,str) and target_id.endswith('#article'):
                    errors.append(f'{rel}: mainContentOfPage points to an Article; use mainEntity instead')
        if q.blank_rel_errors:errors.append(f'{rel}: {q.blank_rel_errors} target=_blank links lack noopener')
        for i,img in enumerate(q.images,1):
            if not img.get('alt','').strip() and not (img.get('alt')=='' and img.get('_decorative_ok')):errors.append(f'{rel}: image {i} missing alt')
            if not img.get('width') or not img.get('height'):warnings.append(f'{rel}: image {i} missing width/height')
        # Books with publisher contacts do not use checkout or unverified ISBN data.
        if rel.as_posix().startswith(('books/','en/books/','de/books/')):
            source=p.read_text(encoding='utf-8').lower()
            published={
                'umm-abbas': ('دار غراب للنشر والتوزيع', 'info@ghorabpublishing.com', '+201111270066'),
                'sirou-fi-alard': ('دار هاوس ١٠١ للنشر والتوزيع', 'info@house101.ae', '+971555023671'),
            }
            slug=rel.parent.name
            forbidden=('available now','اشتر الآن','شراء الآن')
            if slug in published:
                publisher,email,phone=published[slug]
                for required in (publisher, '"creativeworkstatus":"published"', 'id="ordering"'):
                    if required not in source:errors.append(f'{rel}: missing publication field {required}')
                if not any(url.startswith(f'mailto:{email}?subject=') for url in q.hrefs) or f'tel:{phone}' not in q.hrefs:
                    errors.append(f'{rel}: publisher email or phone missing')
                forbidden+=('forthcoming', 'قيد الإصدار', 'in vorbereitung')
            elif slug in ('juhayman','kitab-al-kutub'):
                forbidden+=('دار غراب','دار هاوس','house 101','house101')
            for token in forbidden:
                if token in source:errors.append(f'{rel}: inconsistent publication marker: {token}')
            if re.search(r'\b97[89][0-9\- ]{10,17}\b',source):errors.append(f'{rel}: unverified ISBN-like number')
        # Paired research architecture.
        paired={
          'articles/index.html':('en','https://ahmedalhafiz.com/en/articles/'),
          'research-status/index.html':('en','https://ahmedalhafiz.com/en/research-status/'),
          'articles/ratq-fatq-big-bang/index.html':('en','https://ahmedalhafiz.com/en/articles/ratq-fatq-big-bang/'),
          'articles/ratq-fatq-big-bang/evidence/index.html':('en','https://ahmedalhafiz.com/en/articles/ratq-fatq-big-bang/evidence/'),
          'articles/water-civilization-power/index.html':('en','https://ahmedalhafiz.com/en/articles/water-civilization-power/'),
          'articles/water-civilization-power/evidence/index.html':('en','https://ahmedalhafiz.com/en/articles/water-civilization-power/evidence/'),
          'en/articles/index.html':('ar','https://ahmedalhafiz.com/articles/'),
          'en/research-status/index.html':('ar','https://ahmedalhafiz.com/research-status/'),
          'en/articles/ratq-fatq-big-bang/index.html':('ar','https://ahmedalhafiz.com/articles/ratq-fatq-big-bang/'),
          'en/articles/ratq-fatq-big-bang/evidence/index.html':('ar','https://ahmedalhafiz.com/articles/ratq-fatq-big-bang/evidence/'),
          'en/articles/water-civilization-power/index.html':('ar','https://ahmedalhafiz.com/articles/water-civilization-power/'),
          'en/articles/water-civilization-power/evidence/index.html':('ar','https://ahmedalhafiz.com/articles/water-civilization-power/evidence/'),
        }
        if rel.as_posix() in paired:
            code,url=paired[rel.as_posix()]
            if q.alternates.get(code)!=url:errors.append(f'{rel}: missing/incorrect hreflang {code}')

    for title, rels in title_map.items():
        if len(rels)>1:errors.append(f'duplicate page title {title!r}: {", ".join(map(str,rels))}')
    for description, rels in description_map.items():
        if len(rels)>1:errors.append(f'duplicate meta description {description!r}: {", ".join(map(str,rels))}')

    for p,q in pages.items():
        for h in q.hrefs:
            t=target(root,p,h)
            if t is not None and not t.exists():
                (warnings if args.partial else errors).append(f'{p.relative_to(root)}: broken local link {h} -> {t.relative_to(root) if t.is_relative_to(root) else t}')

    # Every multilingual hreflang group must expose one identical mapping,
    # including the same x-default destination, on every member page.
    canonical_pages={q.canonical:(p,q) for p,q in pages.items() if q.canonical}
    checked_hreflang_groups=set()
    for p,q in pages.items():
        if not q.canonical or not q.alternates:continue
        language_alts={code:url for code,url in q.alternates.items() if code!='x-default'}
        if len(language_alts)<2:continue
        rel=p.relative_to(root)
        if q.lang and q.alternates.get(q.lang)!=q.canonical:
            errors.append(f'{rel}: self hreflang {q.lang!r} does not match canonical')
        member_urls=frozenset(language_alts.values())
        group_key=tuple(sorted(member_urls))
        if group_key in checked_hreflang_groups:continue
        checked_hreflang_groups.add(group_key)
        member_mappings=[]
        for member_url in sorted(member_urls):
            member=canonical_pages.get(member_url)
            if member is None:
                errors.append(f'{rel}: hreflang group target is not a public canonical page: {member_url}')
                continue
            member_path,member_page=member
            member_language_alts={code:url for code,url in member_page.alternates.items() if code!='x-default'}
            if frozenset(member_language_alts.values())!=member_urls:
                errors.append(f'{member_path.relative_to(root)}: hreflang group member set differs from {rel}')
            member_mappings.append((member_path,tuple(sorted(member_page.alternates.items()))))
        if member_mappings:
            reference_path,reference_mapping=member_mappings[0]
            for member_path,mapping in member_mappings[1:]:
                if mapping!=reference_mapping:
                    errors.append(
                        f'{member_path.relative_to(root)}: hreflang mapping differs from '
                        f'{reference_path.relative_to(root)}; all group members must share the same tags and x-default'
                    )

    # Sitemap coverage, local validity, and lastmod truthfulness.
    sm=root/'sitemap.xml'; urls=set(); sitemap_dates={}
    if sm.exists():
        try:
            tree=ET.parse(sm); ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
            for entry in tree.findall('s:url',ns):
                loc=(entry.findtext('s:loc',default='',namespaces=ns) or '').strip()
                lastmod=(entry.findtext('s:lastmod',default='',namespaces=ns) or '').strip()
                if not loc:errors.append('sitemap.xml: URL entry missing loc');continue
                if loc in urls:errors.append(f'sitemap.xml: duplicate loc {loc}');continue
                urls.add(loc); sitemap_dates[loc]=lastmod
        except Exception as e:errors.append(f'sitemap.xml: {e}')
    elif not args.partial:errors.append('sitemap.xml missing')
    for p,q in pages.items():
        if not q.canonical:continue
        if q.canonical not in urls:errors.append(f'{p.relative_to(root)}: canonical absent from sitemap');continue
        for raw in q.jsonld_raw:
            for node in iter_jsonld_nodes(json.loads(raw)):
                if not isinstance(node,dict):continue
                if node.get('@type')=='Dataset':
                    creator=node.get('creator')
                    if not node.get('description') or not isinstance(creator,dict) or creator.get('@type') not in {'Person','Organization'}:
                        errors.append(f'{p.relative_to(root)}: Dataset requires a real description and typed creator')
                if node.get('@type')!='ProfilePage' or node.get('url')!=q.canonical:continue
                modified=node.get('dateModified','')
                try:
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})',modified) or datetime.fromisoformat(modified.replace('Z','+00:00')).tzinfo is None:
                        raise ValueError('expected timezone-aware ISO 8601 DateTime')
                except (TypeError, ValueError):
                    errors.append(f'{p.relative_to(root)}: ProfilePage.dateModified must be ISO 8601 DateTime with timezone')
        dates=canonical_modified_dates(q,q.canonical)
        if len(dates)!=1:
            errors.append(f'{p.relative_to(root)}: expected one canonical JSON-LD dateModified, found {sorted(dates)}')
        else:
            expected_date=next(iter(dates)); actual=sitemap_dates.get(q.canonical,'')
            if actual!=expected_date:errors.append(f'{p.relative_to(root)}: sitemap lastmod {actual!r} != JSON-LD dateModified {expected_date!r}')
    for u in urls:
        p=site_path(root,u)
        if p is not None and not p.exists():(warnings if args.partial else errors).append(f'sitemap.xml: no local page for {u}')

    # XML/JSON feeds and manifest.
    for f in ['articles/feed.xml','en/articles/feed.xml','de/articles/feed.xml']:
        p=root/f
        if not p.exists():errors.append(f'{f}: missing')
        else:
            try:ET.parse(p)
            except Exception as e:errors.append(f'{f}: invalid XML: {e}')
    for f in ['articles/feed.json','en/articles/feed.json','articles/research-index.json','articles/ratq-fatq-big-bang/evidence/claims.json','articles/water-civilization-power/evidence/claims.json']:
        p=root/f
        if not p.exists():errors.append(f'{f}: missing')
        else:
            try:json.loads(p.read_text(encoding='utf-8'))
            except Exception as e:errors.append(f'{f}: invalid JSON: {e}')
    if not (root/'CITATION.cff').exists():errors.append('CITATION.cff missing')

    # Dedicated social cards for the bilingual water dossier.
    social_surfaces={
      'articles/water-civilization-power/index.html':('assets/social/water-civilization-power-ar.png',BASE+'/assets/social/water-civilization-power-ar.png'),
      'articles/water-civilization-power/evidence/index.html':('assets/social/water-civilization-power-ar.png',BASE+'/assets/social/water-civilization-power-ar.png'),
      'en/articles/water-civilization-power/index.html':('assets/social/water-civilization-power-en.png',BASE+'/assets/social/water-civilization-power-en.png'),
      'en/articles/water-civilization-power/evidence/index.html':('assets/social/water-civilization-power-en.png',BASE+'/assets/social/water-civilization-power-en.png'),
    }
    checked_cards=set()
    for page_rel,(card_rel,card_url) in social_surfaces.items():
        page_file=root/page_rel; source=page_file.read_text(encoding='utf-8') if page_file.exists() else ''
        if not source:errors.append(f'{page_rel}: missing social-card surface');continue
        image_id=(expected(root,page_file) or '')+'#image'
        required=(
          f'<meta property="og:image" content="{card_url}">',
          f'<meta property="og:image:secure_url" content="{card_url}">',
          '<meta property="og:image:type" content="image/png">',
          f'<meta name="twitter:image" content="{card_url}">',
          image_id,
        )
        for marker in required:
            if marker not in source:errors.append(f'{page_rel}: dedicated social marker missing: {marker}')
        if 'ahmed-alhafiz-social-card.png' in source:errors.append(f'{page_rel}: generic social card still used')
        if card_rel in checked_cards:continue
        checked_cards.add(card_rel); card=root/card_rel
        if not card.exists():errors.append(f'{card_rel}: dedicated social card missing');continue
        data=card.read_bytes()
        if len(data)<10_000:errors.append(f'{card_rel}: suspiciously small PNG ({len(data)} bytes)')
        if len(data)<24 or data[:8]!=b'\x89PNG\r\n\x1a\n' or data[12:16]!=b'IHDR':
            errors.append(f'{card_rel}: invalid PNG signature/IHDR');continue
        width,height=struct.unpack('>II',data[16:24])
        if (width,height)!=(1200,630):errors.append(f'{card_rel}: expected 1200x630, found {width}x{height}')

    # GA4 measurement integrity: one centralized loader on every public page,
    # but no Analytics request or cookie before explicit opt-in consent.
    ga4_id='G-TYFF6MTK0Y'
    for ga4_asset in ('assets/analytics-ga4-28.js','assets/analytics-indonesia-pilot.js'):
        ga4_path=root/ga4_asset
        if not ga4_path.exists():
            errors.append(f'{ga4_asset}: missing centralized GA4 loader')
        else:
            ga4_source=ga4_path.read_text(encoding='utf-8')
            if ga4_source.count(ga4_id)!=1:errors.append(f'{ga4_asset}: expected exactly one measurement ID {ga4_id}')
            for marker in (
                'allow_google_signals: false',
                'allow_ad_personalization_signals: false',
                'send_page_view: true',
                "const consentKey = 'ahmedalhafiz.analyticsConsent.v1'",
                'data-consent="granted"',
                'data-consent="denied"',
                'function enableAnalytics()',
                'function disableAnalytics()',
            ):
                if marker not in ga4_source:errors.append(f'{ga4_asset}: privacy/measurement marker missing: {marker}')
            enable_pos=ga4_source.find('function enableAnalytics()')
            google_pos=ga4_source.find('googletagmanager.com/gtag/js')
            config_pos=ga4_source.find("window.gtag('config'")
            if enable_pos<0 or google_pos<enable_pos or config_pos<enable_pos:
                errors.append(f'{ga4_asset}: Google Analytics must not load/configure before explicit consent')
    for privacy_rel in ('privacy/index.html','en/privacy/index.html','de/privacy/index.html','id/privacy/index.html'):
        if not (root/privacy_rel).exists():errors.append(f'{privacy_rel}: required privacy page missing')
    for p in htmls:
        page_source=p.read_text(encoding='utf-8')
        ga4_asset='assets/analytics-indonesia-pilot.js' if p.relative_to(root).as_posix().startswith('id/') else 'assets/analytics-ga4-28.js'
        # Attribute order and boolean spelling are not semantic differences.
        # Require exactly one actual deferred external script, not a string or comment.
        count=sum(1 for tag in (pages[p.resolve()].scripts if p.resolve() in pages else []) if tag.get('src')=='/'+ga4_asset+'?v=13.6' and 'defer' in tag and 'async' not in tag and tag.get('type','').lower() in {'','text/javascript','application/javascript'})
        if count!=1:errors.append(f'{p.relative_to(root)}: expected one locale-appropriate centralized GA4 loader tag, found {count}')
        total=page_source.count('/assets/analytics-ga4-28.js')+page_source.count('/assets/analytics-indonesia-pilot.js')
        if total!=1:errors.append(f'{p.relative_to(root)}: duplicate or missing Analytics entry points')
        if ga4_id in page_source:errors.append(f'{p.relative_to(root)}: GA4 measurement ID must stay centralized in {ga4_asset}')

    robots=(root/'robots.txt').read_text(encoding='utf-8') if (root/'robots.txt').exists() else ''
    for token in ['OAI-SearchBot','GPTBot','Sitemap: https://ahmedalhafiz.com/sitemap.xml']:
        if token not in robots:errors.append(f'robots.txt missing {token}')

    # No temporary release machinery may remain in a public branch.
    for pattern in ['.github/*trigger*','.github/*manifest*','.github/workflows/finalize-*.yml','.github/workflows/apply-*.yml']:
        for p in root.glob(pattern):errors.append(f'{p.relative_to(root)}: temporary release machinery must be removed')

    print('=== Site Integrity Audit ===')
    print(f'html_pages: {len(pages)}\ncanonicals: {len(canonical_map)}\nsitemap_urls: {len(urls)}\nerrors: {len(errors)}\nwarnings: {len(warnings)}')
    if warnings:
        print('\nWARNINGS'); [print('-',x) for x in warnings]
    if errors:
        print('\nERRORS'); [print('-',x) for x in errors]; return 1
    print('\nPASS: no blocking integrity errors'); return 0
if __name__=='__main__':sys.exit(main())
