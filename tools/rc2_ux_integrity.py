#!/usr/bin/env python3
"""Verify RC2's actual static interface, not historical CSS class names.

The original UX10 gate is retained and executed on its reviewed baseline.
Runtime footer links, geometry, interactions and responsive covers are checked
in the required real-browser gate. Contact still works without JavaScript via
all four localized About pages.
"""
from pathlib import Path
import json
import hashlib
from bs4 import BeautifulSoup
from book_synopsis_integrity import verify as verify_book_synopses
from author_surface_integrity import verify as verify_author_surfaces
from no_book_excerpts import verify as verify_no_book_excerpts

ROOT=Path(__file__).resolve().parents[1]
LOCALES=('ar','en','de','id')
CONTACTS={'https://www.instagram.com/ahmed_666_8','mailto:hhafz9924@gmail.com'}
COVERS={'umm-abbas':(900,1253),'sirou-fi-alard':(900,1294),'kitab-al-kutub':(900,1354),'juhayman':(800,1200)}

def check(value,context):
    if not value: raise AssertionError(context)

def prefix(lang):return '' if lang=='ar' else '/'+lang

def load(route): return BeautifulSoup((ROOT/route.lstrip('/')/'index.html').read_text(encoding='utf-8'),'html.parser')

def links(node):return {a.get('href') for a in node.select('a[href]')}

def portrait(img,context,small=False):
    check(img is not None,context+' portrait missing')
    expected=('/assets/portraits/ahmed-alhafiz-348.webp','348','435') if small else ('/ahmed-alhafiz-author.png','1229','1536')
    check((img.get('src'),img.get('width'),img.get('height'))==expected and img.get('alt'),context+' portrait identity or accessibility drift')
    if small:
        check(img.find_parent('a',href=True) is not None,context+' portrait link missing')

def portrait_assets():
    # Keep both the approved original and the existing visually reviewed derivative intact.
    for rel,expected_size,expected_sha in (
        ('ahmed-alhafiz-author.png',202060,'4d3595f42d9bb19b549ddbcccd538f47ac2cad11'),
        ('assets/portraits/ahmed-alhafiz-348.webp',10236,'02f2cfec02947196b1628f4a91b85343157b9ed8'),
    ):
        data=(ROOT/rel).read_bytes()
        check(len(data)==expected_size,rel+' byte size drift')
        actual=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
        check(actual==expected_sha,rel+' approved image bytes drift')

def cover(img,slug,context,full=False):
    w,h=COVERS[slug]; check(img is not None,context+' missing cover')
    check(img.get('alt') and (img.get('width'),img.get('height'))==(str(w),str(h)),context+' cover dimensions or alt drift')
    original='/'+slug+'-cover.webp'
    if full:check(img.get('src')==original,context+' original cover missing')
    else:
        src=f'/assets/book-covers/{slug}-360.webp'; check(img.get('src')==src and img.get('sizes'),context+' responsive cover missing')
        expected={src+' 360w',f'/assets/book-covers/{slug}-540.webp 540w',original+f' {w}w'}
        check({x.strip() for x in img.get('srcset','').split(',')}==expected,context+' cover source set drift')
    check((ROOT/original.lstrip('/')).is_file(),context+' original image missing')

def main():
    portrait_assets()
    verify_book_synopses()
    verify_author_surfaces()
    verify_no_book_excerpts()
    pages=sorted(p for p in ROOT.rglob('*.html') if '.git' not in p.parts and p.name not in {'404.html','google904951439b331720.html'})
    check(len(pages)>=307,'public page inventory incomplete')
    cards=0;errors=[]
    for path in pages:
        rel=str(path.relative_to(ROOT));raw=path.read_text(encoding='utf-8');s=BeautifulSoup(raw,'html.parser')
        try:
            lang=s.html.get('lang');check(lang in LOCALES,rel+' invalid locale');base=prefix(lang)
            check(s.html.get('dir')==('rtl' if lang=='ar' else 'ltr'),rel+' wrong direction')
            check(len(s.select('header.mast#top'))==1 and len(s.select('header.mast nav'))==1,rel+' unified header missing')
            nav=s.select_one('header.mast nav');wanted={base+'/',base+'/articles/',base+'/about/',base+('/#works' if lang=='id' else '/books/')}
            check(len(nav.select('a[href]'))==4 and links(nav)==wanted,rel+' wrong navigation')
            check(s.select_one('header .signature').get('href')==base+'/',rel+' header identity destination')
            check(len(s.select('footer'))==1 and len(s.select('footer#site-footer'))==1,rel+' footer missing/duplicate')
            f=s.footer;check({base+'/about/',base+'/privacy/','#top'}<=links(f),rel+' static footer destinations')
            check(f.select_one('small') and f.select_one('small').get_text(strip=True),rel+' footer identity missing')
            check(f.select_one('[data-open=settings]') is not None and not f.select('[data-open=languages], .langs, [hreflang]'),rel+' footer controls drift')
            check(len(s.select('script[src="/a/main.js?v=13.4"][defer]'))==1,rel+' footer controller missing or stale')
            check('https://github.com/Ahmed-Alhafiz' not in raw,rel+' GitHub public identity')
            check(not s.select('.identity-links,.shell.nav-wrap,.skip-link'),rel+' legacy layout')
            for block in s.select('script[type="application/ld+json"]'):json.loads(block.get_text())
            for img in s.select('img.original-cover.grid'):
                slug=next((k for k in COVERS if img.get('src','').endswith('/'+k+'-360.webp')),None)
                check(slug,rel+' unknown cover');cover(img,slug,rel)
                check(img.find_parent(class_='coverbox') is not None and img.find_parent('a',href=True) is not None,rel+' cover card inaccessible');cards+=1
        except (AssertionError,AttributeError,ValueError) as e: errors.append(str(e))
    for lang in LOCALES:
        base=prefix(lang)
        try:
            h=load(base+'/');a=load(base+'/about/')
            portrait(h.select_one('header img.portrait'),base+' home',small=True);portrait(a.select_one('main img.portrait.large'),base+' profile')
            check(h.select_one('header img.portrait').find_parent('a').get('href')==base+'/about/',base+' portrait about destination')
            check(len(a.select('#contact'))==1,base+' profile contact section')
            contacts=a.select('#contact a.contact-channel');check(len(contacts)==2 and {x.get('href') for x in contacts}==CONTACTS,base+' official channels')
            check(all(x.select_one('small[dir=ltr]') for x in contacts),base+' unsafe account direction')
            for s in (h,a):check(len(s.select('main img.original-cover.grid'))==4,base+' four works missing')
            if lang=='id':continue
            catalogue=load(base+'/books/');check(catalogue.select_one('main.books') and len(catalogue.select('main img.original-cover.grid'))==4,base+' book catalogue')
            for slug in COVERS:
                route=base+'/books/'+slug+'/';b=load(route)
                check(b.select_one('main.book .bookfront .bookinfo .overline') is not None,route+' publication status missing')
                check(len(b.select('main.book .bookfront button.displayCover[data-open=fullcover]'))==1,route+' cover trigger')
                cover(b.select_one('button.displayCover img'),slug,route)
                cover(b.select_one('dialog#fullcover img.original-cover.full'),slug,route,True)
                check(bool(b.select_one('#ordering'))==(slug in {'umm-abbas','sirou-fi-alard'}),route+' publication/order status drift')
                check(not b.select('[data-open=passage],dialog#passage,.bookinfo figure'),route+' manuscript excerpt remains')
                check(b.select_one('.bookacts a[href]') is not None,route+' book action missing')
        except (AssertionError,AttributeError,ValueError) as e:errors.append(str(e))
    if errors:raise SystemExit('\n'.join(errors))
    check(cards>=44,'book card count incomplete')
    print(f'RC2 static UX passed: {len(pages)} localized public surfaces, {cards} original-artwork responsive cards, 12 cover/detail pages, 4 static contact fallbacks. Dynamic footer and geometry verified in browser gate.')

if __name__=='__main__':main()
