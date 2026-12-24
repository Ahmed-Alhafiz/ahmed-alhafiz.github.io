#!/usr/bin/env python3
"""Check real redesigned navigation links and featured cards, not old CSS hooks."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import re

ROOT = Path(__file__).resolve().parents[1]
HOST = 'https://ahmedalhafiz.com'
LANGUAGES = {'ar': 'العربية', 'en': 'English', 'de': 'Deutsch', 'id': 'Bahasa Indonesia'}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class Node:
    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.text = []


class Surface(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.lang = None
        self.canonicals = []
        self.alternates = {}
        self.language_dialogs = 0
        self.trigger_labels = []
        self.language_links = []
        self.disabled = []
        self.featured = []
        self.featured_regions = 0
        self.featured_triggers = []
        self.main_links = []

    def inside(self, tag=None, ident=None, cls=None):
        return any((tag is None or x.tag == tag) and (ident is None or x.attrs.get('id') == ident)
                   and (cls is None or cls in (x.attrs.get('class') or '').split()) for x in self.stack)

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs); a = n.attrs
        if tag == 'html': self.lang = a.get('lang')
        if tag == 'link':
            if a.get('rel') == 'canonical': self.canonicals.append(a.get('href'))
            if a.get('rel') == 'alternate' and a.get('hreflang'):
                lang = a['hreflang']
                assert lang not in self.alternates, f'duplicate hreflang {lang}'
                self.alternates[lang] = a.get('href')
        if tag == 'dialog' and a.get('id') == 'languages': self.language_dialogs += 1
        if a.get('id') == 'selected-list': self.featured_regions += 1
        if tag == 'button' and a.get('data-pick') == 'select': self.featured_triggers.append(a)
        if tag == 'a' and self.inside(tag='main') and a.get('href'): self.main_links.append(a['href'])
        if tag == 'a' and self.inside(tag='dialog', ident='languages'):
            self.language_links.append((a.get('hreflang'), a.get('href'), a.get('lang')))
        if tag == 'bdi' and self.inside(tag='dialog', ident='languages') and self.inside(cls='untranslated'):
            parent = next(x for x in reversed(self.stack) if 'untranslated' in (x.attrs.get('class') or '').split())
            self.disabled.append((a.get('lang'), parent.attrs.get('aria-disabled')))
        if tag == 'a' and self.inside(ident='selected-list'):
            assert 'entry' in (a.get('class') or '').split() and a.get('href'), 'invalid featured card'
            n.title = []
        if tag not in VOID: self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_data(self, data):
        for n in self.stack: n.text.append(data)
        if self.inside(tag='h3'):
            for n in self.stack:
                if hasattr(n, 'title'): n.title.append(data)

    def handle_endtag(self, tag):
        if tag in VOID: return
        index = next((i for i in range(len(self.stack)-1, -1, -1) if self.stack[i].tag == tag), None)
        if index is None: return
        n = self.stack[index]
        if tag == 'button' and n.attrs.get('data-open') == 'languages' and any(x.tag == 'header' for x in self.stack[:index]):
            self.trigger_labels.append((n.attrs, ''.join(n.text).strip()))
        if hasattr(n, 'title'): self.featured.append((n.attrs['href'], ' '.join(''.join(n.title).split())))
        del self.stack[index:]


def parse(html):
    p = Surface(); p.feed(html); p.close(); return p


def absolute(value, canonical):
    url = urljoin(canonical, value or '')
    p = urlsplit(url)
    assert p.scheme == 'https' and p.netloc == 'ahmedalhafiz.com' and not p.query and not p.fragment, f'not a canonical local page: {url}'
    return url


def language_links(p, expected=None):
    assert p.lang in LANGUAGES, 'unknown document language'
    assert len(p.canonicals) == 1, 'unique canonical required'
    canonical = absolute(p.canonicals[0], HOST+'/')
    if expected is None: expected = {k:v for k,v in p.alternates.items() if k != 'x-default'}
    assert set(expected) <= set(LANGUAGES), 'unknown alternate language'
    assert not expected or expected.get(p.lang) == canonical, 'self alternate missing/drifted'
    assert p.language_dialogs == 1 and len(p.trigger_labels) == 1, 'language dialog/trigger missing or duplicate'
    trigger, label = p.trigger_labels[0]
    assert trigger.get('aria-label') and label == LANGUAGES[p.lang], 'current locale label missing/drifted'
    actual = {}
    for lang, href, native in p.language_links:
        assert lang in LANGUAGES and lang != p.lang and lang == native and lang not in actual, 'incorrect language link identity'
        actual[lang] = absolute(href, canonical)
    wanted = {k:v for k,v in expected.items() if k != p.lang}
    assert actual == wanted, f'visible alternate map drift: expected {wanted}, got {actual}'
    missing = set(LANGUAGES) - {p.lang} - set(wanted)
    assert len(p.disabled) == len(missing) and {k for k,v in p.disabled if v == 'true'} == missing, 'missing/incorrect unavailable-language state'
    return actual


def featured_cards(p):
    assert p.featured_regions == 1 and len(p.featured_triggers) == 1, 'featured list/selector missing'
    trigger = p.featured_triggers[0]
    assert trigger.get('aria-controls') == 'selected-list' and trigger.get('aria-pressed') == 'true', 'featured selector state drift'
    assert len(p.featured) == 4 and len({u for u,_ in p.featured}) == 4 and all(t for _,t in p.featured), 'four distinct featured article titles required'
    return [(absolute(u,p.canonicals[0]),t) for u,t in p.featured]


def main():
    n = 0
    for p in sorted(ROOT.rglob('*.html')):
        if '.git' in p.parts or p.name in {'404.html','google904951439b331720.html'}: continue
        try: language_links(parse(p.read_text(encoding='utf-8')))
        except AssertionError as e: raise AssertionError(f'{p.relative_to(ROOT)}: {e}') from e
        n += 1
    print(f'Language surface passed: {n} public pages, actual dialog links/current label and unavailable states match their alternates.')

if __name__ == '__main__': main()
