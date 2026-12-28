"""Reproduce the limited December 28 Arabic paper revision from its fixed source.

Changes are applied to the historical comparison copy only. Its text, links,
HTML order and structured data are still compared by the corpus verifier.
"""
from pathlib import Path
import json
import re
from bs4 import BeautifulSoup
from xml.sax.saxutils import escape

ED = json.loads(Path(__file__).with_name('talisman-edition.json').read_text(encoding='utf-8'))
PAGE = 'articles/found-talisman-paper-what-to-do/index.html'
PATH = '/' + PAGE.removesuffix('index.html')
URL = 'https://ahmedalhafiz.com' + PATH


def revise_paper(rel, before, current, root):
    if rel != PAGE:
        return
    assert before.h1.get_text() == ED['previous'] and before.title.string == ED['previous'] + ' | أحمد الحافظ'
    before.h1.string = ED['title']
    before.title.string = ED['title'] + ' | أحمد الحافظ'
    desc, = before.select('meta[name=description]')
    assert desc['content'] == ED['original_summary']
    desc['content'] = ED['summary']
    for key in ('title', 'description'):
        assert current.select_one(f'meta[property="og:{key}"]')['content'] == ED['title' if key == 'title' else 'summary']
    assert current.select_one('.article-deck').get_text() == ED['lead']
    for el in before.select('script[type="application/ld+json"]'):
        obj = json.loads(el.string)
        for record in obj.get('@graph', [obj]):
            if record.get('@type') == 'Article':
                assert record['url'] == URL and record['headline'] == ED['previous']
                assert record['description'] == record['abstract'] == ED['original_summary']
                record.update(headline=ED['title'], description=ED['summary'], abstract=ED['summary'])
                record['citation'].extend(ED['sources'])
                record['keywords'].append('سحر مكتوب في ورقة')
        el.string = type(el.string)(json.dumps(obj, ensure_ascii=False))
    article, = before.select('article.article-body')
    for old, new in ED['edits']:
        node, = [s for s in article.find_all(string=True) if old in s]
        assert node.count(old) == 1
        node.replace_with(str(node).replace(old, new))
    fifth, = article.select('#section-5')
    fifth.insert_before(BeautifulSoup(ED['addition']+'\n', 'html.parser'))
    refs, = article.select('.references ol')
    refs.append(BeautifulSoup(ED['references']+'\n', 'html.parser'))
    review, = [s for s in before.select_one('.article-meta').find_all(string=True) if ED['old_review'] in s]
    review.replace_with(str(review).replace(ED['old_review'], ED['review']))
    rows = json.loads((root / 'search-ar.json').read_text(encoding='utf-8'))[PATH]
    assert rows == [[n['id'], ' '.join(n.get_text().split())] for n in current.select('main [data-locus]')]
    assert len(rows) == len({row[0] for row in rows}) == 54
    assert {a['href'] for a in current.select('article sup a')} == {'#ref-'+str(i) for i in range(1, 12)}


PREVIOUS_TIME = '2026-12-25T16:45:15Z'


def paper_schema(rel, data):
    if rel == PAGE:
        article, = data.values()
        assert article['url'] == URL and article['dateModified'] == PREVIOUS_TIME
        article['dateModified'] = ED['stamp']
    return data


def paper_feed(rel, raw):
    name = str(rel)
    if name not in {'articles/feed.json','articles/feed.xml','articles/research-index.json'}:
        return raw
    data = raw.decode('utf-8')
    if name.endswith('.xml'):
        old, = [e for e in re.findall(r'<entry>.*?</entry>', data, re.S) if '<id>'+URL+'</id>' in e]
        assert '<title>'+ED['previous']+'</title>' in old and ED['original_summary'] in old
        entry = old.replace(ED['previous'], escape(ED['title'])).replace(ED['original_summary'], escape(ED['summary']))
        previous = '<updated>'+PREVIOUS_TIME+'</updated>'
        assert entry.count(previous) == 1
        entry = entry.replace(previous, '<updated>'+ED['stamp']+'</updated>')
        header, marker, entries = data.replace(old, entry).partition('<entry>')
        from datetime import datetime
        stamps = re.findall(r'<updated>([^<]+)</updated>', entries)
        latest = max(stamps, key=lambda stamp: datetime.fromisoformat(stamp.replace('Z','+00:00')))
        header = re.sub(r'<updated>[^<]+</updated>', '<updated>'+latest+'</updated>', header)
        return (header+marker+entries).encode('utf-8')
    doc = json.loads(data)
    row, = [item for item in doc['items'] if item['url'] == URL]
    assert row['title'] == ED['previous'] and row['summary'] == ED['original_summary']
    row.update(title=ED['title'], summary=ED['summary'])
    if name.endswith('feed.json'):
        assert row['date_modified'] == PREVIOUS_TIME and row['content_text'] == ED['original_summary']
        row.update(content_text=ED['summary'], date_modified=ED['stamp'])
    else:
        assert row['version'] == '1.0'
        row['version'] = '2.0'
        row['arabic_additional_sources'] = ED['sources']
    return (json.dumps(doc, ensure_ascii=False, indent=2)+'\n').encode('utf-8')


def verify_counts(root):
    """Count first-party articles separately from the stand-alone reading guide."""
    def read(rel):
        return BeautifulSoup((root / rel).read_text(encoding='utf-8'), 'html.parser')

    index = read('articles/index.html')
    entries = index.select('#library-groups a.entry[href]')
    assert len(entries) == len({a['href'] for a in entries})
    assert [a['href'] for a in entries if not a['href'].startswith('/articles/')] == ['/guides/arabic-psychological-horror/']
    assert index.select_one('output[data-total]').get_text() == f'{len(entries)} / {len(entries)} مادة'
    for page in [read('index.html'), read('books/index.html')]:
        for book in range(4):
            card, = page.select(f'a.indexlink[href="/articles/?book={book}"]')
            paths = [a['href'] for a in entries if a['data-b'] == str(book)]
            count = sum(path.startswith('/articles/') for path in paths)
            number = str(count).translate(str.maketrans('0123456789','٠١٢٣٤٥٦٧٨٩'))
            label = number + ' مقالًا' + (' ودليل' if len(paths) > count else '')
            assert card.get_text(strip=True) == label, (book, label)
