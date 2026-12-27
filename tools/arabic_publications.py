"""Verify Arabic editions added after the in-place V19 revision."""
import json
from hashlib import sha256
from pathlib import Path
import re
from bs4 import BeautifulSoup
from xml.sax.saxutils import escape

HERE = Path(__file__).parent
ORIGIN = 'https://ahmedalhafiz.com'
READINGS = json.loads((HERE / 'arabic-publications.json').read_text(encoding='utf-8'))
assert len(set(e['index']['url'] for e in READINGS)) == len(READINGS)


def feed_bytes(path, raw, additions=READINGS):
    name = str(path)
    if name not in ('articles/feed.xml', 'articles/feed.json', 'articles/research-index.json'):
        return raw
    for release in additions:
        x = release['index']
        clock = release['stamp']
        text = raw.decode('utf-8')
        assert x['url'] not in text, x['url']
        if name.endswith('.xml'):
            top, marker, entries = text.partition('  <entry>')
            assert marker and top.count('<updated>') == 1
            top = re.sub(r'<updated>[^<]+</updated>', '<updated>'+clock+'</updated>', top)
            data = (f'  <entry><title>{escape(x["title"])}</title><id>{x["url"]}</id>'
                    f'<link href="{x["url"]}" /><published>{clock}</published>'
                    f'<updated>{clock}</updated><summary>{escape(x["summary"])}</summary></entry>\n')
            raw = (top+data+marker+entries).encode('utf-8')
        else:
            doc = json.loads(text)
            if name.endswith('/feed.json'):
                item = dict(id=x['url'], url=x['url'], title=x['title'], summary=x['summary'],
                            content_text=x['summary'], date_published=clock, date_modified=clock,
                            tags=[x['review'], x['book']])
            else:
                item = x
                doc['generated'] = clock[:10]
            doc['items'].insert(0, item)
            raw = (json.dumps(doc, ensure_ascii=False, indent=2)+'\n').encode('utf-8')
    return raw


def verify_readings(root):
    search = json.loads((root / 'search-ar.json').read_text(encoding='utf-8'))
    hub = BeautifulSoup((root / 'articles/index.html').read_text(encoding='utf-8'), 'html.parser')
    count = 95 + len(READINGS)
    catalog = hub.select('#library-groups a.entry[href]')
    assert len(catalog) == len({a['href'] for a in catalog}) == count
    output, = hub.select('output[data-total]')
    assert int(output['data-total']) == count
    for release in READINGS:
        x = release['index']
        route = '/articles/'+x['slug']+'/'
        assert ORIGIN + route == x['url']
        page = BeautifulSoup((root / route.strip('/') / 'index.html').read_text(encoding='utf-8'), 'html.parser')
        prose, = page.select('main article .prose')
        assert sha256(str(prose).encode('utf-8')).hexdigest() == release['html_sha256'], route
        assert page.h1.get_text() == x['title'] and page.html['lang'] == 'ar' and page.html['dir'] == 'rtl'
        assert [node['href'] for node in page.select('#contents a.jump')] == [
            '#'+node['id'] for node in prose.select('h2[id]')] + ['#related-reading']
        assert all(len(page.select(a['href'])) == 1 for a in page.select('main a[href^="#"]') if a['href']!='#')
        assert search[route] == [[n['id'], ' '.join(n.get_text().split())] for n in prose.select('[data-locus]')]
        sources = [a['href'] for a in prose.select('ol.refs a[href^="https://"]')]
        assert sources == x['primary_sources'] and len(sources) == len(set(sources)) >= 3
        node, = [v for v in json.loads(page.select_one('script[type="application/ld+json"]').string)['@graph'] if v['@type']=='Article']
        assert node['citation'] == sources and node['datePublished'] == release['stamp']
        for target in release['linked_from']:
            source = BeautifulSoup((root / target.strip('/') / 'index.html').read_text(encoding='utf-8'), 'html.parser')
            assert source.select_one('main a[href="'+route+'"]'), (target,route)
        assert page.select_one('main a[data-article-to-book][href="/books/'+x['book']+'/"]'), route
        for path, digest in release['art'].items():
            assert sha256((root / path).read_bytes()).hexdigest() == digest
    print('Arabic publications verified', len(READINGS), 'additional readings and', count, 'catalogue entries')


if __name__ == '__main__':
    verify_readings(HERE.parent)
