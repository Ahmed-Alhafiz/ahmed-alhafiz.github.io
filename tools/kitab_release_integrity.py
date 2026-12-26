"""Protect four explicitly approved Kitab al-Kutub Arabic editions without rebaselining earlier publications."""
from pathlib import Path
import json
import hashlib
from bs4 import BeautifulSoup
ROOT = Path(__file__).resolve().parents[1]
RELEASE = json.loads(Path(__file__).with_name('kitab-17-20-release.json').read_text(encoding='utf-8'))

def expected_kitab_additions(rel, raw):
    name = str(rel)
    source = raw.decode('utf-8') if name in ('articles/feed.json', 'articles/feed.xml', 'articles/research-index.json') else None
    if source is None:
        return raw
    if name == 'articles/feed.xml':
        old = '<updated>' + RELEASE['atom_previous_updated'] + '</updated>'
        # The newest prior article may have the same timestamp as the feed header.
        # Only the feed header is revised; historical entry timestamps remain intact.
        header, marker, entries = source.partition('  <entry>')
        assert marker and header.count(old) == 1
        header = header.replace(old, '<updated>' + RELEASE['stamp'] + '</updated>', 1)
        source = header + marker + entries
        source = source.replace('  <entry>', RELEASE['atom_entries'] + '  <entry>', 1)
    else:
        items = RELEASE['feed_entries'] if name == 'articles/feed.json' else RELEASE['register_entries']
        if name == 'articles/research-index.json':
            assert source.count('"generated": "' + RELEASE['day'] + '"') == 1
        prefix = '"items": [\n'
        assert source.count(prefix) == 1
        inserted = ',\n'.join('\n'.join('    ' + line for line in json.dumps(item, ensure_ascii=False, indent=2).splitlines()) for item in items)
        source = source.replace(prefix, prefix + inserted + ',\n', 1)
    return source.encode('utf-8')

def verify(root=ROOT):
    assert [a['approved_number'] for a in RELEASE['articles']] == [17, 18, 19, 20]
    assert [len(a['references']) for a in RELEASE['articles']] == [24, 25, 24, 26]
    search = json.loads((root / 'search-ar.json').read_text(encoding='utf-8'))
    for item in RELEASE['articles']:
        path = root / item['route'].lstrip('/') / 'index.html'
        raw = path.read_text(encoding='utf-8')
        soup = BeautifulSoup(raw, 'html.parser')
        prose, = soup.select('main .prose')
        assert soup.html['lang'] == 'ar' and soup.html['dir'] == 'rtl'
        assert soup.h1.get_text() == item['title']
        body = raw.split('<div class="prose">', 1)[1].split('</div><details class="morelinks">', 1)[0]
        assert body == item['body_html'], (path, 'approved recovered HTML changed')
        refs = [{'id': el['id'], 'links': [a['href'] for a in el.select('a[href^="https://"]')]} for el in prose.select('section.references > div.reference')]
        assert refs == item['references'], (path, 'reference order or URLs changed')
        actual_rows = [[node['id'], ' '.join(node.get_text().split())] for node in prose.select('[data-locus]')]
        assert actual_rows == item['search_rows'] == search[item['route']], (path, 'search differs from approved content')
        targets = [a['href'] for a in soup.select('#contents a.jump')]
        assert targets == ['#' + h for h in item['heading_ids']] + ['#related-reading']
        assert all(len(soup.select(h)) == 1 for h in targets)
        schema = json.loads(soup.select_one('script[type="application/ld+json"]').get_text())
        article, = [n for n in schema['@graph'] if n['@type'] == 'Article']
        assert article['citation'] == item['citation_urls']
        assert all(a['href'][1:] in {e['id'] for e in soup.select('[id]')} for a in prose.select('a[href^="#"]'))
        assert not soup.select('a[href$="article.pdf"]')
        assert soup.select_one('a[data-article-to-book][href="/books/kitab-al-kutub/"]')
    print('KITAB_RELEASE: four Arabic web transcriptions, 99 reference groups, search derivatives and contents preserved.')

if __name__ == '__main__':
    verify()
