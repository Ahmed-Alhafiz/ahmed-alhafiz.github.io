#!/usr/bin/env python3
"""Protect reviewed article/evidence links without counting author profiles as sources.

The immutable release manifest records source targets on the published pre-redesign
commit. New references are allowed; removal or replacement needs a reviewed
manifest change. Unicode percent encoding is normalized, ASCII reserved escapes
are deliberately not decoded (so %2F cannot be treated as a path separator).
"""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'audit-reports/reviewed-source-links-2026-12-24.json'
ROUTE = re.compile(r'^(?:(?:en|de|id)/)?(?:articles|guides)/[^/]+/(?:evidence/)?index\.html$')
SOCIAL = {'https://medium.com/@AhmedAlhafiz', 'https://www.instagram.com/ahmed_666_8'}


def normalized(url):
    def decode(match):
        part = match.group()
        raw = bytes.fromhex(part.replace('%', ''))
        try:
            value = raw.decode('utf-8')
        except UnicodeDecodeError:
            return part.upper()
        return value if all(ord(c) > 127 for c in value) else part.upper()
    return re.sub(r'(?:%[89A-Fa-f][0-9A-Fa-f])+|%[0-7][0-9A-Fa-f]', decode, url.strip())


class SourceLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_main = False
        self.links = set()
        self.social = set()
    def handle_starttag(self, tag, attrs):
        if tag == 'main':
            self.in_main = True
        if tag != 'a':
            return
        value = dict(attrs).get('href', '') or ''
        u = urlsplit(value)
        if value in SOCIAL:
            self.social.add(value)
        if (self.in_main and u.scheme in {'http', 'https'} and u.hostname
                and u.hostname.lower() not in {'ahmedalhafiz.com', 'www.ahmedalhafiz.com'}
                and value not in SOCIAL):
            self.links.add(normalized(value))
    def handle_endtag(self, tag):
        if tag == 'main':
            self.in_main = False


def links(path):
    p = SourceLinks(); p.feed(path.read_text(encoding='utf-8')); p.close()
    return p.links


def fingerprint(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def verify(root=ROOT, manifest=MANIFEST):
    data = json.loads(manifest.read_text(encoding='utf-8'))
    assert data['base_commit'] == '940d2bd428b51d212ac3300876f185ef3bc64773'
    values = data['sha256_inventory']
    assert len(set(values)) == len(values) and all(re.fullmatch(r'[0-9a-f]{64}', x) for x in values)
    pages = data['pages']
    assert len(pages) == data['protected_pages'] == 274
    assert sum(len(v) for v in pages.values()) == data['protected_link_occurrences'] == 3662
    for rel, indices in pages.items():
        assert ROUTE.fullmatch(rel) and len(indices) == len(set(indices)), rel
        expected = {values[i] for i in indices}
        p = root / rel
        assert p.is_file(), f'{rel}: protected page missing'
        actual = {fingerprint(x) for x in links(p)}
        # V42, Arabic reference 8 only. Keep the 2026-12-24 inventory
        # immutable. Require the Jilka review and reject the unrelated MRI
        # link even if both URLs occur. No shared or translated substitutions.
        if rel == 'articles/spiritual-healing-exploitation-safeguarding/index.html':
            old = fingerprint('https://pubmed.ncbi.nlm.nih.gov/35836610/')
            new = fingerprint('https://pubmed.ncbi.nlm.nih.gov/40160384/')
            assert old in expected and new not in expected and old not in actual, rel
            expected = (expected - {old}) | {new}
            assert len(expected) == len(indices)
        # S04a. Require Francaviglia's publisher record for Arabic Ma'rib
        # only. Reject the old DOI even if the correct link is also present.
        if rel == 'articles/marib-dam-sayl-al-arim/index.html':
            old = fingerprint('https://doi.org/10.1006/jasc.2000.0518')
            new = fingerprint('https://www.sciencedirect.com/science/article/pii/S0305440399905186')
            assert old in expected and new not in expected and old not in actual, rel
            expected = (expected - {old}) | {new}
            assert len(expected) == len(indices)
        missing = expected - actual
        assert not missing, f'{rel}: {len(missing)} approved source destinations missing: {sorted(missing)}'
    return len(pages), data['protected_link_occurrences']


if __name__ == '__main__':
    n, m = verify()
    print(f'Reviewed source integrity passed: {m} source destinations on {n} protected article/evidence pages; official author profiles are not counted as references.')
