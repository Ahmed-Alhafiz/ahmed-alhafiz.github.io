"""Reproduce the finite V15 reader edits from the pinned original edition."""
from pathlib import Path
import json

SNIPPETS = json.loads(Path(__file__).with_name('reader-snippets.json').read_text(encoding='utf-8'))
assert len(SNIPPETS) == 22
assert sum('title' in spec for spec in SNIPPETS.values()) == 18
assert sum('description' in spec for spec in SNIPPETS.values()) == 5
FAMILY = 'de/articles/umm-abbas-family-fear/index.html'
SUMMARY = ('Eine literarische Lektüre darüber, wie familiäre Angst in Ahmed Alhafiz’ '
           'geplantem Roman zum Streit um Maryams Stimme wird.')
CURRENT = SUMMARY.replace('geplantem Roman', 'Roman')
OLD_ALT = 'Umschlag des geplanten Romans Umm Abbas von Ahmed Alhafiz'
RECORDS = {
    'articles/research-index.json': 1,
    'de/articles/feed.json': 2,
    'de/articles/feed.xml': 1,
}


def expected_page(rel, original):
    """Only alter exact original snippets. Never derive expectations from candidate HTML."""
    for field, (before, after) in SNIPPETS.get(rel, {}).items():
        assert before != after and after.strip() == after and '<' not in after
        if field == 'title':
            assert len(original.select('title')) == 1 and original.title.string == before, rel
            assert 20 <= len(after) <= 70
            original.title.string = after
        else:
            assert field == 'description' and 65 <= len(after) <= 160
            meta, = original.select('meta[name=description]')
            assert meta['content'] == before, rel
            meta['content'] = after
    if rel == FAMILY:
        # The novel is published. Drop the obsolete "planned" modifier only.
        cover, = [e for e in original.select('img[alt]') if e['alt'] == OLD_ALT]
        cover['alt'] = OLD_ALT.replace('geplanten Romans', 'Romans')
        block, = [e for e in original.select('script[type="application/ld+json"]')
                  if SUMMARY in e.get_text()]
        assert block.string.count(SUMMARY) == 1
        script = block.string
        script.replace_with(type(script)(script.replace(SUMMARY, CURRENT)))
    return original


def expected_publication(rel, raw):
    count = RECORDS.get(str(rel))
    if not count:
        return raw
    assert raw.count(SUMMARY.encode()) == count, rel
    return raw.replace(SUMMARY.encode(), CURRENT.encode())


JUMPS = {
    'articles/magic-with-personal-photo/index.html': (
        ('#section-1', 'صورة على الهاتف'), ('#section-5', 'هل الأعراض دليل؟'),
        ('#section-6', 'وصلني تهديد')),
    'articles/sprinkled-magic-water-door-evidence/index.html': (
        ('#section-3', 'لون الماء وتكراره'), ('#section-4', 'التعب بعد رؤيته'),
        ('#section-6', 'كيف أتصرّف؟')),
}


def verify_shortcuts(rel, candidate):
    """Ensure every added shortcut goes to a real, visible section of the same article."""
    menus = candidate.select('.answer-paths')
    if rel not in JUMPS:
        assert not menus, (rel, 'unreviewed shortcut navigation')
        return
    menu, = menus
    assert menu.name == 'nav' and menu.get('aria-label') == 'انتقل إلى سؤالك'
    assert menu.find_previous_sibling().get('id') == 'answer'
    assert not menu.select('[hidden],[data-locus],[data-unit],[data-support-unit],[data-supplement]')
    links = menu.find_all(True)
    assert all(a.name == 'a' and a.string and len(a.contents) == 1 for a in links)
    assert tuple((a['href'], a.string) for a in links) == JUMPS[rel], rel
    assert menu.get_text(strip=True) == ''.join(label for _, label in JUMPS[rel])
    for link in links:
        heading, = candidate.select(link['href'])
        assert heading.name == 'h2' and heading.find_parent('article') and not heading.has_attr('hidden')
