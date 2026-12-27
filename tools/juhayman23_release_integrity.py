"""Protect the author-approved V2 article 23 without modifying prior approvals."""
from pathlib import Path
import json
import hashlib
from bs4 import BeautifulSoup
ROOT = Path(__file__).resolve().parents[1]
RELEASE = json.loads(Path(__file__).with_name('juhayman-23-release.json').read_text(encoding='utf-8'))

def expected_23(rel, raw):
    name = str(rel)
    if name not in ('articles/feed.json', 'articles/feed.xml', 'articles/research-index.json'):
        return raw
    source = raw.decode('utf-8')
    if name == 'articles/feed.xml':
        old = '<updated>' + RELEASE['atom_previous_updated'] + '</updated>'
        header, marker, entries = source.partition('  <entry>')
        assert marker and header.count(old) == 1
        source = header.replace(old, '<updated>' + RELEASE['stamp'] + '</updated>', 1) + RELEASE['atom_entry'] + marker + entries
    else:
        item = RELEASE['feed_entry'] if name == 'articles/feed.json' else RELEASE['register_entry']
        if name == 'articles/research-index.json':
            assert source.count('"generated": "2026-12-26"') == 1
            source = source.replace('"generated": "2026-12-26"', '"generated": "' + RELEASE['day'] + '"', 1)
        prefix = '"items": [\n'
        assert source.count(prefix) == 1
        inserted = '\n'.join('    ' + line for line in json.dumps(item, ensure_ascii=False, indent=2).splitlines())
        source = source.replace(prefix, prefix + inserted + ',\n', 1)
    return source.encode('utf-8')

def verify_23(root=ROOT):
    item = RELEASE['article']
    path = root / item['route'].lstrip('/') / 'index.html'
    soup = BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
    prose, = soup.select('main .prose')
    assert soup.html['lang'] == 'ar' and soup.html['dir'] == 'rtl'
    assert soup.h1.get_text() == item['title']
    actual = hashlib.sha256(' '.join(prose.get_text().split()).encode()).hexdigest()
    assert actual == item['body_text_sha256'], (path, 'approved text mismatch', actual)
    refs = [{'id': li['id'], 'links': [a['href'] for a in li.select('a[href^="https://"]')]} for li in prose.select('ol.refs > li')]
    assert refs == item['references']
    search = json.loads((root / 'search-ar.json').read_text(encoding='utf-8'))
    rows = [[node['id'], ' '.join(node.get_text().split())] for node in prose.select('[data-locus]')]
    assert rows == item['search_rows'] == search[item['route']]
    targets = [a['href'] for a in soup.select('#contents a.jump')]
    assert targets == ['#' + h for h in item['heading_ids']] + ['#related-reading']
    assert all(len(soup.select(h)) == 1 for h in targets)
    schema = json.loads(soup.select_one('script[type="application/ld+json"]').get_text())
    article, = [n for n in schema['@graph'] if n['@type'] == 'Article']
    assert article['citation'] == item['citation_urls']
    assert all(a['href'][1:] in {e['id'] for e in soup.select('[id]')} for a in prose.select('a[href^="#"]'))
    assert 'ملحق تحريري' not in prose.get_text()
    print('JUHAYMAN_23: approved body, 20 reference groups, exact search derivatives and contents preserved.')

if __name__ == '__main__':
    verify_23()
