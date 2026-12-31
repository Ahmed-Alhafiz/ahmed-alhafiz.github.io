#!/usr/bin/env python3
"""Preserve the audited publication across the reader-layout migration.

The original, unmodified historical checks run on the immutable published commit.
The current edition must independently preserve the ordered substantive body,
metadata, semantic markup, references, accessibility and navigation destinations.
Neither historical digests nor approval records are rebaselined to the redesign.
"""
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
import argparse
from functools import lru_cache
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from bs4 import BeautifulSoup
from content_parity_review import arabic_destination
from book_synopsis_integrity import allowed_id_synopsis
from author_surface_integrity import approved_contact_change
from reviewed_source_integrity import normalized, verify as verify_sources
from manuscript_withdrawal_integrity import historical_page, verify_search_derivatives
from edition_dates import expected_articles, expected_record, review_event
from arabic_corrections import corrected_text, corrected_schema, corrected_feed
from arabic_publications import READINGS, feed_bytes, verify_readings
from arabic_reader19 import verify_19, expected_19
from talisman_edition import revise_paper, paper_feed, verify_counts, paper_schema
from reader_editions import check_study, original_outline, verify_publication
from reader_editions import expected_page, expected_publication, verify_shortcuts
from juhayman_release_integrity import expected_additions, verify as verify_juhayman_release
from kitab_release_integrity import expected_kitab_additions, verify as verify_kitab_release
from juhayman22_release_integrity import expected_22, verify_22
from juhayman23_release_integrity import expected_23, verify_23

ROOT = Path(__file__).resolve().parents[1]
BASE = '940d2bd428b51d212ac3300876f185ef3bc64773'
HOST = 'https://ahmedalhafiz.com'
READING = re.compile(r'^(?:(?:en|de|id)/)?(?:articles|guides)/[^/]+/index\.html$')
ROOTS = ('.reading-body', '.article-body', '.article-prose', '.prose')
# These original controls and metadata have been relocated into the reading
# header, notes dialog and closing/navigation areas. They are tested separately.
MOVED = '.article-meta,.eyebrow,.byline,.author,.status-note,.breadcrumbs,.kicker'
CONTROLS = '.article-footer-nav,.article-actions'


def norm(value):
    return re.sub(r'\s+', ' ', value).strip()


def parse(path):
    return BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')


def text(el):
    return norm(el.get_text())


def url(href, rel):
    return normalized(urljoin(HOST + '/' + rel.removesuffix('index.html'), href))


def annotations(soup):
    """Remove only genuine, accessible destination labels, not arbitrary text."""
    for marker in soup.select('span.destination'):
        a = marker.find_parent('a')
        if (text(marker) != 'Dalam bahasa Arab' or marker.get('lang') != 'id'
                or marker.get('dir') != 'ltr' or a is None or a.get('hreflang') != 'ar'
                or not arabic_destination(a.get('href', ''))):
            continue
        label = a.get('aria-label', '')
        marker.decompose()
        # The original label can be an explicit source label or the link text.
        # Quotation spacing and a redundant explicit Arabic-language indication
        # are the only allowable label normalizations here.
        suffix = '. Dalam bahasa Arab'
        if label.endswith(suffix):
            spoken = label.removesuffix(suffix)
            visible = text(a)
            def spoken_key(s):
                return norm(s.replace('« ', '«').replace(' »', '»').removesuffix(' (bahasa Arab)'))
            a['aria-label'] = '' if spoken_key(spoken) == spoken_key(visible) else spoken
        if a.get('hreflang') == 'ar':
            a['data-verified-arabic-destination'] = 'true'
    return soup


def body(soup, original):
    root = next((soup.main.select_one(s) for s in ROOTS if soup.main.select_one(s) is not None), None)
    if root is None:
        root = soup.main if original else soup.main.select_one('.prosebody')
    assert root is not None, 'article reading body missing'
    # The following controls are additional UI, not prose. Reject a malformed
    # control before removing it, and do not remove a protected translation unit.
    if not original:
        for el in root.select('button.inter'):
            assert el.get('data-open') == 'passage' and not el.select('[data-unit],[data-support-unit],[data-supplement]'), 'unexpected reading control'
            el.decompose()
        for el in root.select('aside.read-next'):
            assert len(el.select('a[href]')) == 1 and not el.select('[data-unit],[data-support-unit],[data-supplement]'), 'malformed additional reading suggestion'
            el.decompose()
        for el in root.select('details.morelinks > summary'):
            assert not el.select('[data-unit],[data-support-unit],[data-supplement]'), 'protected unit in disclosure control'
            el.decompose()
    for el in root.select('h1,' + MOVED + ',' + CONTROLS):
        el.decompose()
    return root


def links(root, rel):
    out = []
    for a in root.select('a[href]'):
        label = text(a)
        if not label and a.find('img') and 'kept-cover' in a.get('class', []):
            # Image-only book links are a new UI affordance around the original
            # image. Image content, source, dimensions and alt are compared below.
            assert a.img.get('alt') and re.fullmatch(r'/(?:en/|de/)?books/[^/]+/', urlsplit(url(a['href'],rel)).path), (rel, 'unnamed or invalid image link')
            continue
        out.append((label, url(a['href'], rel), a.get('aria-label') or '',
                    a.get('hreflang') or '', a.get('data-verified-arabic-destination') == 'true',
                    tuple(sorted((k,v) for k,v in a.attrs.items() if k in {
                        'data-article-to-book','data-lang','data-article-slug','data-book-slug'}))))
    return out


@lru_cache(maxsize=None)
def actual_language(href):
    p = urlsplit(href)
    if p.scheme != 'https' or p.netloc != 'ahmedalhafiz.com': return None
    dest = ROOT / unquote(p.path).lstrip('/')
    if dest.is_dir(): dest = dest/'index.html'
    if not dest.is_file() or dest.suffix != '.html' or not dest.resolve().is_relative_to(ROOT.resolve()): return None
    doc=parse(dest)
    return doc.html.get('lang') if doc.html else None


def same_links(before, after, rel):
    assert len(before) == len(after), (rel, 'reading link count', len(before), len(after))
    for a,b in zip(before, after):
        assert a[:3] == b[:3], (rel, 'reading link target/label/order changed', a[:3], b[:3])
        assert a[3] == b[3] or (b[3] and b[3] == actual_language(b[1])), (rel, 'reading link language changed', a, b)
        assert set(a[5]) <= set(b[5]), (rel, 'approved event routing lost', a[5], b[5])


def tables(root):
    return [[[(cell.name, text(cell), cell.get('colspan','1'), cell.get('rowspan','1'))
              for cell in row.select(':scope > th,:scope > td')]
             for row in table.select('tr')] for table in root.select('table')]


def quotes(root):
    return [(text(x), x.get('lang',''), x.get('dir','')) for x in root.select('blockquote')]


def images(root, rel):
    return [(url(x['src'],rel), x.get('alt'), x.get('width'), x.get('height')) for x in root.select('img[src]')]


def article_schema(soup):
    out = {}
    for node in soup.select('script[type="application/ld+json"]'):
        value = json.loads(node.get_text())
        for item in value.get('@graph',[value]):
            if item.get('@type') in ('Article','ScholarlyArticle'):
                assert item['@id'] not in out, 'duplicate article schema'
                out[item['@id']] = item
    return out


def units(soup):
    out = {}
    for attr in ('data-unit','data-support-unit','data-supplement'):
        for el in soup.select(f'[{attr}]'):
            key = (attr, el[attr])
            assert key not in out, ('duplicate approved unit',key)
            out[key] = text(el)
    return out


def compare(base, candidate, rel):
    a = expected_page(rel, historical_page(base, rel))
    corrected_text(rel, a)
    b = annotations(parse(candidate / rel))
    verify_19(rel, a, b, candidate)
    revise_paper(rel, a, b, candidate)
    verify_shortcuts(rel, b)
    check_study(rel, b, candidate)
    assert a.html.get('lang') == b.html.get('lang') and a.html.get('dir') == b.html.get('dir'), (rel,'locale/direction')
    old_units, new_units = units(a), units(b)
    # A literary guide is counted in the total. Preserve the historical unit key for comparison.
    if rel == 'articles/index.html':
        assert ('data-unit', 'مقالًا') in old_units and ('data-unit', 'مقالًا') not in new_units
        new_units[('data-unit', 'مقالًا')] = new_units.pop(('data-unit', 'مادة'))
    assert not (new_units.keys()-old_units.keys()), (rel,'unexpected new translation units')
    for key, before in old_units.items():
        after = new_units.get(key)
        # Only the catalogue counter changes as checked Arabic publications are added.
        catalogue_count = (rel == 'articles/index.html' and key == ('data-unit', 'مقالًا')
                           and before == '87 / 87 مقالًا' and after == f'{95+len(READINGS)} / {95+len(READINGS)} مادة')
        assert before == after or catalogue_count or approved_contact_change(rel,key,before,after) or allowed_id_synopsis(rel,key,before,after), (rel,'approved translation unit drift',key)
    if not READING.fullmatch(rel):
        return False
    assert len(a.select('h1')) == len(b.select('h1')) == 1 and text(a.h1) == text(b.h1), (rel,'visible title changed')
    assert text(a.title) == text(b.title), (rel,'SEO title changed')
    for key in ('description','robots'):
        old = [x.get('content') for x in a.select(f'meta[name="{key}"]')]
        new = [x.get('content') for x in b.select(f'meta[name="{key}"]')]
        assert old == new, (rel,'metadata changed',key)
    expected = paper_schema(rel, expected_articles(rel, article_schema(a)))
    expected = corrected_schema(rel, expected)
    assert expected == article_schema(b), (rel, 'complete Article structured data changed')
    # A moved author/review/date/section note must still be represented in the
    # actual main document (including its openable notes dialog), not JSON-LD.
    current_main = text(b.main)
    for el in a.main.select(MOVED):
        assert text(el) in current_main, (rel,'original review/publication note missing',text(el)[:120])
    old_targets = {url(x['href'],rel) for x in a.main.select('a[href]') if not x['href'].startswith('#')}
    new_targets = {url(x['href'],rel) for x in b.select('a[href]') if not x['href'].startswith('#')}
    assert old_targets <= new_targets, (rel,'original main destination missing',sorted(old_targets-new_targets))
    # Preserve the sequence, not merely the presence, of the actual prose.
    old,new = body(a,True),original_outline(rel, body(b,False))
    assert text(old) == text(new), (rel,'ordered complete reading text changed')
    same_links(links(old,rel),links(new,rel),rel)
    assert tables(old) == tables(new), (rel,'table rows/cells/headers changed')
    assert quotes(old) == quotes(new), (rel,'quotation text or direction changed')
    assert images(old,rel) == images(new,rel), (rel,'approved image, dimensions or alternative text changed')
    return True


def verify(base, candidate=ROOT):
    # Preserve original audit records, all original historical verifiers and
    # published source metadata/feeds/assets, except deliberately migrated UI.
    protected = set(base.glob('audit-reports/indonesian-*.json')) | set(base.glob('tools/indonesian_*_integrity.py'))
    protected.add(base/'tools/publication_snapshot.py')
    for name in ('articles','en/articles','de/articles','id/articles','guides','id/guides'):
        protected.update(p for p in (base/name).rglob('*') if p.is_file() and p.suffix != '.html')
    for p in protected:
        rel=p.relative_to(base)
        expected = expected_23(rel, expected_22(rel, expected_kitab_additions(rel, expected_additions(rel, expected_publication(rel, expected_record(rel, p.read_bytes()))))))
        assert (candidate/rel).is_file(), str(rel)
        record = feed_bytes(rel, expected_19(rel, expected))
        verify_publication(rel, corrected_feed(rel, paper_feed(rel, record)), (candidate/rel).read_bytes())
    paths=sorted(str(p.relative_to(base)) for p in base.rglob('*.html') if p.name not in {'404.html','google904951439b331720.html'})
    count=0
    for rel in paths:
        assert (candidate/rel).is_file(), (rel,'protected page missing')
        count += compare(base,candidate,rel)
    assert count == 264 and len(paths)==307, ('incomplete baseline coverage',count,len(paths))
    # The ID corpus remains published and consent-gated, not draft or noindex.
    for p in (candidate/'id').rglob('index.html'):
        s=parse(p)
        assert s.html.get('lang')=='id' and s.html.get('dir')=='ltr', str(p)
        assert not any('noindex' in (x.get('content') or '').lower() for x in s.select('meta[name=robots]')), str(p)
        assert len(s.select('script[src="/assets/analytics-indonesia-pilot.js?v=13.6"]'))==1, str(p)
    verify_sources(candidate)
    verify_search_derivatives(candidate)
    verify_juhayman_release(candidate)
    verify_kitab_release(candidate)
    verify_22(candidate)
    verify_23(candidate)
    verify_readings(candidate)
    verify_counts(candidate)
    review_event(candidate)
    print(f'Reviewed content integrity passed: {count} ordered complete reading bodies; {len(paths)} approved page/unit surfaces; source targets, metadata, tables, quotations, links and images preserved.')


def historical(base):
    scripts=sorted((base/'tools').glob('indonesian_*_integrity.py'))
    assert len(scripts)==11
    for script in scripts:
        subprocess.run([sys.executable,str(script)],cwd=base,check=True)
    print('All 11 original historical release verifiers passed on the immutable published baseline.')
    subprocess.run([sys.executable,str(base/'tools/ux_integrity.py')],cwd=base,check=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline-dir',type=Path,help='Local offline verification only; CI uses pinned Git commit')
    args=parser.parse_args()
    if args.baseline_dir:
        historical(args.baseline_dir)
        verify(args.baseline_dir)
    else:
        sha=subprocess.check_output(['git','rev-parse',BASE+'^{commit}'],cwd=ROOT,text=True).strip()
        assert sha == BASE, 'immutable historical baseline unavailable'
        with tempfile.TemporaryDirectory(prefix='approved-publication-') as temp:
            d=Path(temp); archive=d/'baseline.tar'
            subprocess.run(['git','archive','--format=tar','--output='+str(archive),BASE],cwd=ROOT,check=True)
            with tarfile.open(archive) as tf: tf.extractall(d,filter='data')
            archive.unlink()
            historical(d)
            verify(d)


if __name__ == '__main__':
    main()
