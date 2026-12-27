"""Pin the Arabic second edition and four snippet trials independently of page layout."""
from pathlib import Path
from hashlib import sha256
from urllib.parse import urljoin
import json
import re
from xml.sax.saxutils import escape

ED = json.loads(Path(__file__).with_name('arabic-reader-19.json').read_text(encoding='utf-8'))
PAGE = 'articles/before-big-bang-science-limits/index.html'
PATH = '/' + PAGE.removesuffix('index.html')
URL = 'https://ahmedalhafiz.com' + PATH


def revise_schema(obj):
    for item in obj.get('@graph', [obj]):
        kind = item.get('@type')
        if kind in ('WebPage', 'Article'):
            assert item['url'] == URL and item['dateModified'] == '2026-10-15'
            field = 'name' if kind == 'WebPage' else 'headline'
            assert item[field] in (ED['previous'], ED['title'])
            item[field] = ED['title']
            item['dateModified'] = ED['clock'][:10]
            item['description'] = ED['metadata'][PAGE]['description'][1]
            if kind == 'Article':
                item['abstract'] = ED['summary']
                item['citation'] = list(dict.fromkeys(item['citation'] + ED['sources']))
        if kind == 'BreadcrumbList':
            for entry in item['itemListElement']:
                if entry.get('name') == ED['previous']:
                    entry['name'] = ED['title']
    return obj


def expected_19(rel, original):
    """Update exactly one entry. The existing byte-for-byte feed test follows."""
    rel = str(rel)
    if rel not in {'articles/feed.json','articles/feed.xml','articles/research-index.json'}:
        return original
    raw = original.decode('utf-8')
    if rel.endswith('.xml'):
        entry, = [e for e in re.findall(r'<entry>.*?</entry>', raw, re.S) if '<id>'+URL+'</id>' in e]
        assert '<title>'+ED['previous']+'</title>' in entry
        changed = entry
        for tag, key in [('title','title'), ('summary','summary'), ('updated','clock')]:
            changed, n = re.subn(f'<{tag}>.*?</{tag}>', f'<{tag}>{escape(ED[key])}</{tag}>', changed, flags=re.S)
            assert n == 1
        raw = re.sub(r'<updated>.*?</updated>', '<updated>'+ED['clock']+'</updated>', raw, count=1)
        return raw.replace(entry, changed).encode('utf-8')
    obj = json.loads(raw)
    item, = [x for x in obj['items'] if x['url'] == URL]
    assert item['title'] == ED['previous']
    item.update(title=ED['title'], summary=ED['summary'])
    if rel.endswith('feed.json'):
        item.update(date_modified=ED['clock'], content_text=ED['summary'])
    else:
        item['primary_sources'] = list(dict.fromkeys(item['primary_sources'] + ED['sources']))
        item['version'] = '2.0'
    return (json.dumps(obj, ensure_ascii=False, indent=2)+'\n').encode('utf-8')


def verify_19(rel, before, current, root):
    if rel not in ED['metadata']:
        return
    record = ED['metadata'][rel]
    title, description = record['title'], record['description']
    assert before.title.string == title[0]
    before.title.string = title[1]
    description_tag, = before.select('meta[name=description]')
    assert description_tag['content'] == description[0]
    description_tag['content'] = description[1]
    for key, value in (('title', title[1]), ('description', description[1])):
        node, = current.select(f'meta[property="og:{key}"]')
        assert node['content'] == value
    if rel != PAGE:
        return
    assert ' '.join(before.h1.get_text().split()) == ED['previous']
    before.h1.string = ED['title']
    assert current.select_one('p.article-deck').get_text() == ED['lead']
    for node in before.select('script[type="application/ld+json"]'):
        node.string = type(node.string)(json.dumps(revise_schema(json.loads(node.get_text())), ensure_ascii=False))
    old, = before.select('main article.article-body')
    new, = current.select('main article.article-body')
    for article, key in [(old, 'original_hash'), (new, 'edition_hash')]:
        assert sha256(str(article).encode('utf-8')).hexdigest() == ED[key], (rel, key)
    assert set(ED['anchors']) <= {node['id'] for node in current.select('[id]')}
    hrefs = {a['href'] for a in current.main.select('a[href]')}
    assert set(ED['sources']) <= hrefs
    assert {urljoin(URL, a['href']) for a in old.select('a[href]') if not a['href'].startswith('#')} <= {urljoin(URL, target) for target in hrefs}
    for selector in ('blockquote','table'):
        def texts(node):
            return [' '.join(el.get_text().split()) for el in node.select(selector)]
        assert texts(old) == texts(new), selector
    rows = json.loads((root / 'search-ar.json').read_text(encoding='utf-8'))[PATH]
    assert rows == [[n['id'], ' '.join(n.get_text().split())] for n in current.select('main [data-locus]')]
    # Use the independent edition only after both full DOM digests have matched.
    from bs4 import BeautifulSoup
    old.replace_with(BeautifulSoup(ED['body'], 'html.parser').article)
