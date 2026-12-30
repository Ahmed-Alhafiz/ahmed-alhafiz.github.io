"""Reproduce the finite reader edits through V37 from the pinned original edition."""
from hashlib import sha256
from pathlib import Path
import json

SNIPPETS = json.loads(Path(__file__).with_name('reader-snippets.json').read_text(encoding='utf-8'))
assert len(SNIPPETS) == 24
assert sum('title' in spec for spec in SNIPPETS.values()) == 20
assert sum('description' in spec for spec in SNIPPETS.values()) == 7
# Arabic search titles, descriptions, shortcuts and contextual reading suggestions.
# Match the previous reviewed edition first. Preserve every body and Article record.
QUESTIONS_FILE = Path(__file__).with_name('reading-questions-ar.json')
assert sha256(QUESTIONS_FILE.read_bytes()).hexdigest() == '6382c29afb654aedc84af12a95779773be7749b36fbef2b5af134ab713e9dbe4'
QUESTIONS = json.loads(QUESTIONS_FILE.read_text(encoding='utf-8'))
assert len(QUESTIONS) == 31
assert len({spec['title'][1] for spec in QUESTIONS.values()}) == len(QUESTIONS)
assert len({spec['description'][1] for spec in QUESTIONS.values()}) == len(QUESTIONS)
assert {row['followup']['url'].lstrip('/') + 'index.html' for row in QUESTIONS.values()} == set(QUESTIONS)


COMPANION_PAGE = 'articles/wala-bara-in-islam/index.html'
PREVIOUS_READING = '/articles/difference-between-ruya-and-dreams/'
CURRENT_READING = '/articles/how-certainty-becomes-violence/'
READING_LABEL = 'كيف يتحول اليقين الجماعي إلى عنف؟'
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


ENGLISH_LEADS = {
    "en/articles/memory-gaps-unremembered-actions/index.html": [
        "When the trace of an action remains but the memory is missing: a medical and religious reading of Maryam’s scenes and the Dark Margin, separating a clue from its cause.",
        "A memory gap is a stretch of time or part of an event you cannot recall. In the novel Umm Abbas, Maryam finds messages sent from her account. What can the messages tell her, and what would she need a witness to confirm?"
    ],
    "en/articles/river-civilizations-water-state/index.html": [
        "A river supplies water, sediment and transport. Cities and states require a society to organize work, records, maintenance and fair access amid flood and drought.",
        "A river could irrigate a field and carry its grain to market. It could also wash away the harvest. How did communities along the Nile, the Tigris and the Euphrates manage that risk? And why did some Indus cities grow beside old river channels?"
    ]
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
    if rel in ENGLISH_LEADS:
        before, after = ENGLISH_LEADS[rel]
        deck, = original.select('p.article-deck')
        assert deck.string == before
        deck.string = after
        old, revised = SNIPPETS[rel]['description']
        matches = 0
        for tag in original.select('script[type="application/ld+json"]'):
            obj = json.loads(tag.string)
            for record in obj.get('@graph', [obj]):
                if record.get('@type') == 'Article':
                    assert record['description'] == old
                    record['description'] = revised
                    matches += 1
            tag.string = type(tag.string)(json.dumps(obj, ensure_ascii=False))
        assert matches == 1
    if rel == 'guides/arabic-psychological-horror/index.html':
        # The Arabic guide predates publication. Retain the original review dates.
        ending = 'والديني من دون أن تكون هذه الصفحة مراجعة للعمل أو ادعاءً بانتشاره قبل صدوره.'
        replacement = ('والديني. صدرت الرواية عن دار غراب. يقدّمها هذا الدليل مثالًا على الرعب النفسي، '
                       'ولا يقيّم جودتها أو مدى انتشارها.')
        passage, = [p for p in original.main.select('p') if p.string and p.string.endswith(ending)]
        passage.string = passage.string.removesuffix(ending) + replacement
    if rel == FAMILY:
        # The novel is published. Drop the obsolete "planned" modifier only.
        cover, = [e for e in original.select('img[alt]') if e['alt'] == OLD_ALT]
        cover['alt'] = OLD_ALT.replace('geplanten Romans', 'Romans')
        block, = [e for e in original.select('script[type="application/ld+json"]')
                  if SUMMARY in e.get_text()]
        assert block.string.count(SUMMARY) == 1
        script = block.string
        script.replace_with(type(script)(script.replace(SUMMARY, CURRENT)))
    if rel == COMPANION_PAGE:
        # Only the two navigation lists. Preserve the argument and its sources.
        entries = (
            ('.links-list p', 'https://ahmedalhafiz.com', 'الفرق بين الرؤيا والحلم وحديث النفس'),
            ('.related-panel li', '', 'الفرق بين الرؤيا والحلم'),
        )
        for selector, origin, old_label in entries:
            link, = original.select(f'{selector} > a[href="{origin}{PREVIOUS_READING}"]')
            assert link.string == old_label and len(link.contents) == 1
            link['href'] = origin + CURRENT_READING
            link.string = READING_LABEL
    if rel in QUESTIONS:
        edition = QUESTIONS[rel]
        meta, = original.select('meta[name=description]')
        title, revised = edition['title']
        desc, summary = edition['description']
        assert original.title.string == title and meta['content'] == desc, rel
        assert title != revised and 20 <= len(revised) <= 70 and revised == revised.strip()
        assert desc != summary and 65 <= len(summary) <= 160 and summary == summary.strip()
        assert '<' not in revised + summary
        original.title.string = revised
        meta['content'] = summary
    return original


def expected_publication(rel, raw):
    count = RECORDS.get(str(rel))
    if not count:
        return raw
    assert raw.count(SUMMARY.encode()) == count, rel
    return raw.replace(SUMMARY.encode(), CURRENT.encode())


JUMPS = {
    'articles/found-talisman-paper-what-to-do/index.html': (('#section-7', 'كيف أتخلّص منها؟'), ('#section-4', 'لمستُها، فماذا أفعل؟'), ('#section-3', 'إن كان فيها قرآن')),
    'articles/sleep-paralysis-jathoom/index.html': (('#presence', 'الإحساس بوجود شخص'), ('#during', 'وقت الجاثوم'), ('#doctor', 'متى أراجع الطبيب؟')),
    'articles/age-of-universe-13-8-billion-years/index.html': (('#rough', 'طريقة الحساب'), ('#cmb', 'أقدم ضوء'), ('#checks', 'أعمار النجوم')),
    'articles/before-big-bang-science-limits/index.html': (('#layers', 'ما الذي نعرفه؟'), ('#models', 'هل سبقنا كون؟'), ('#first-order', 'حديث بدء الخلق')),
    'articles/major-signs-of-the-hour-in-order/index.html': (('#section-2', 'العلامات العشر'), ('#section-3', 'الترتيب الثابت'), ('#section-6', 'هل ظهر الدخان؟')),
    'en/articles/memory-gaps-unremembered-actions/index.html': (
        ('#section-6', 'When to get urgent help'), ('#section-2', 'What a memory gap means'), ('#section-3', 'Possible causes')),
    'en/articles/river-civilizations-water-state/index.html': (
        ('#mesopotamia', 'Mesopotamian canals'), ('#indus', 'The Indus exception'), ('#egypt', 'The Nile flood')),
    'articles/magic-with-personal-photo/index.html': (
        ('#section-1', 'صورة على الهاتف'), ('#section-5', 'هل الأعراض دليل؟'),
        ('#section-6', 'وصلني تهديد')),
    'articles/sprinkled-magic-water-door-evidence/index.html': (
        ('#section-3', 'لون الماء وتكراره'), ('#section-4', 'التعب بعد رؤيته'),
        ('#section-6', 'كيف أتصرّف؟')),
}


for path, edition in QUESTIONS.items():
    if 'jumps' in edition:
        assert path not in JUMPS and len(edition['jumps']) == 3
        assert len({href for href, _ in edition['jumps']}) == 3
        JUMPS[path] = tuple(map(tuple, edition['jumps']))


def verify_suggestion(rel, candidate):
    notes = candidate.select('aside.read-next.related-question')
    if rel not in QUESTIONS:
        assert not notes, rel
        return
    spec = QUESTIONS[rel]
    for key in ('title', 'description'):
        card, = candidate.select(f'meta[property="og:{key}"]')
        assert card['content'] == spec[key][1], rel
        for other in candidate.select(f'meta[name="twitter:{key}"]'):
            assert other['content'] == spec[key][1], rel
    note, = notes
    assert note.find_parent('article') and not note.has_attr('hidden')
    assert not note.select('[hidden],[data-locus],[data-unit],[data-support-unit],[data-supplement]')
    follow = spec['followup']
    context, link = note.find_all(True)
    assert context.name == 'small' and context.string == follow['context'], rel
    assert link.name == 'a' and link.string == follow['label'], rel
    assert link['href'] == follow['url'] and rel != link['href'].lstrip('/') + 'index.html'
    assert note.get_text(strip=True) == follow['context'] + follow['label']
    heading = note.find_next_sibling()
    assert heading.name == 'h2' and heading.get('id') == follow['before'], rel


def verify_shortcuts(rel, candidate):
    """Ensure every added shortcut goes to a real, visible section of the same article."""
    verify_suggestion(rel, candidate)
    if rel == COMPANION_PAGE:
        assert not candidate.select(f'a[href$="{PREVIOUS_READING}"]')
        for area in ('.links-list #line-v13-120', '.related-panel li'):
            link, = candidate.select(f'{area} > a[href="{CURRENT_READING}"]')
            assert link.string == READING_LABEL and len(link.contents) == 1
        index = json.loads(Path(__file__).resolve().parents[1].joinpath('search-ar.json').read_text(encoding='utf-8'))
        rows = index['/articles/wala-bara-in-islam/']
        assert [row for row in rows if row[0] == 'line-v13-120'] == [['line-v13-120', READING_LABEL]]
    menus = candidate.select('.answer-paths')
    if rel not in JUMPS:
        assert not menus, (rel, 'unreviewed shortcut navigation')
        return
    menu, = menus
    if rel in ENGLISH_LEADS:
        _, lead = ENGLISH_LEADS[rel]
        assert candidate.select_one('p.article-deck').get_text() == lead
        path = '/' + rel.removesuffix('index.html')
        search = json.loads(Path(__file__).resolve().parents[1].joinpath('search-en.json').read_text(encoding='utf-8'))
        assert [row for row in search[path] if row[0] == 'line-v13-1'] == [['line-v13-1', lead]]
        assert candidate.select_one('meta[property="og:title"]')['content'] == candidate.title.string
        assert candidate.select_one('meta[property="og:description"]')['content'] == SNIPPETS[rel]['description'][1]
    label = 'Jump to a section' if rel in ENGLISH_LEADS else 'انتقل إلى سؤالك'
    assert menu.name == 'nav' and menu.get('aria-label') == label
    assert menu.find_previous_sibling().get('id') == 'answer'
    assert not menu.select('[hidden],[data-locus],[data-unit],[data-support-unit],[data-supplement]')
    links = menu.find_all(True)
    assert all(a.name == 'a' and a.string and len(a.contents) == 1 for a in links)
    assert tuple((a['href'], a.string) for a in links) == JUMPS[rel], rel
    assert menu.get_text(strip=True) == ''.join(label for _, label in JUMPS[rel])
    for link in links:
        heading, = candidate.select(link['href'])
        assert heading.name == 'h2' and heading.find_parent('article') and not heading.has_attr('hidden')


# Each new web text is pinned in full in addition to the pre-existing outline test.
# Values are SHA-256 of parsed .prose, the public PDF edition, then reading time.
STUDIES = {
    'articles/bayah-in-islam/index.html': (
        'adbd863f027aa2b6175ef03d831742099064edc22cb298339cc1a34782c345a3',
        '256147a174f28bb17a9d0f61a4ef18f84c88b8579d5ff2b48b7ca3a080c5a85e', 28),
    'articles/battle-of-ayn-jalut/index.html': (
        '6a673786fe07cf791b01d594a765b2f21dc62e907c4389bef89224f534da6912',
        '0f232370254f8dccb12655d369e129879590eca9806ead9c778877fa4fb76fdf', 37),
}


# Keep the immutable editions pinned alongside the approved derivatives.
ORIGINAL_STUDY_PDFS = {
    'articles/bayah-in-islam/article.pdf':
        '708016d60feb76b0861a69b3eeb70503f1c565ca712c2da29a2846ec5108c167',
    'articles/battle-of-ayn-jalut/article.pdf':
        '116ed51938e232afe315cf78b92f8715a2e47d93eb049ff3825a776ba7d1c29d',
}


def verify_publication(rel, original, candidate):
    """Only these two PDF editions may differ, and both endpoints are pinned."""
    from hashlib import sha256
    name = str(rel)
    if name in ORIGINAL_STUDY_PDFS:
        assert sha256(original).hexdigest() == ORIGINAL_STUDY_PDFS[name], name
        key = str(rel.with_name('index.html'))
        assert sha256(candidate).hexdigest() == STUDIES[key][1], name
    else:
        assert candidate == original, (name, 'protected publication record changed')


def check_study(rel, candidate, root):
    if rel not in STUDIES:
        return
    from hashlib import sha256
    prose_hash, pdf_hash, minutes = STUDIES[rel]
    prose, = candidate.select('main .prose')
    assert sha256(str(prose).encode('utf-8')).hexdigest() == prose_hash, (rel, 'study body changed')
    assert sha256((root / rel).with_name('article.pdf').read_bytes()).hexdigest() == pdf_hash, rel
    assert candidate.select_one('.stamp .estimate').get_text() == f'{minutes} دقيقة'
    route = '/' + rel.removesuffix('index.html')
    index = json.loads((root / 'search-ar.json').read_text(encoding='utf-8'))
    assert index[route] == [
        [node['id'], ' '.join(node.get_text().split())] for node in prose.select('[data-locus]')
    ], (rel, 'search differs from visible text')
    targets = [a['href'] for a in prose.select('.study-map a')]
    assert targets == [f'#study-{n}' for n in range(1, 13)]
    menu = [a['href'] for a in candidate.select('#contents a.jump')]
    assert [s for s in menu if s in targets] == targets and len(set(menu)) == len(menu)
    for href in menu:
        assert len(prose.select(href)) == 1, (rel, href)
    assert {a['href'] for a in prose.select('sup.cite a')} == {
        '#' + source['id'] for source in prose.select('ol.refs > li')
    }


def original_outline(rel, prose):
    """Project both hash-checked expansions back onto their original reading order.

    All original sentences, list items, references, PDF links and reading anchors
    must still compare to the immutable source, independently of the edition hashes.
    """
    if rel not in STUDIES:
        return prose
    from bs4 import BeautifulSoup
    result = BeautifulSoup('<div class="prose"></div>', 'html.parser').div
    selectors = [
        '#line-v13-1', '#line-v13-2', '#sub-1', '#line-v13-4', '#line-v13-5',
        '#sub-2', '.study-map ol',
    ]
    if rel == 'articles/bayah-in-islam/index.html':
        selectors.extend(('#line-v13-7', '#line-v13-8'))
    else:
        selectors.extend(('#sub-3', '#line-v13-8', '#sub-4', '#line-v13-10',
                          '#sub-5', '#line-v13-12', '#sub-6', '#line-v13-14',
                          'ol.refs', '#line-v13-15'))
    for selector in selectors:
        part, = prose.select(selector)
        if selector == '.study-map ol':
            for anchor in part.select('li > a'):
                anchor.unwrap()
        for citation in part.select('sup.cite'):
            previous = citation.previous_sibling
            if isinstance(previous, str):
                previous.replace_with(previous.rstrip())
            citation.decompose()
        result.append(part)
    return result
