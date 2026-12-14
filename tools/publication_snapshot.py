"""Recover reviewed historical text without exempting current navigation."""
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://ahmedalhafiz.com"
REVISIONS = json.loads(
    (ROOT / "audit-reports/book-publication-editorial-revisions-2026-11-22.json").read_text()
)
MULTILINGUAL_OVERLAY = json.loads(
    (ROOT / "audit-reports/umm-abbas-multilingual-technical-overlay-2026-12-14.json").read_text()
)["pages"]
SIROU_PILOT_OVERLAY = json.loads(
    (ROOT / "audit-reports/sirou-german-pilot-overlay-2026-12-14.json").read_text()
)["pages"]
SIROU_COMPLETE_OVERLAY = json.loads(
    (ROOT / "audit-reports/sirou-german-complete-overlay-2026-12-14.json").read_text()
)["pages"]
LOCALE_URL_FIELDS = {
    "ar": "url", "en": "english_url", "de": "german_url", "id": "indonesian_url"
}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def historical_text(path):
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text()
    # Undo the newer technical release before applying November's character
    # offsets. Validate both the current bytes and the recovered preimage.
    for overlays in (SIROU_COMPLETE_OVERLAY, SIROU_PILOT_OVERLAY, MULTILINGUAL_OVERLAY):
        overlay = overlays.get(rel)
        if overlay is None:
            continue
        if digest(text) != overlay["after_sha256"]:
            raise ValueError(f"{path}: text does not match the reviewed multilingual overlay")
        for offset, published, previous in reversed(overlay["fragments"]):
            if text[offset:offset + len(published)] != published:
                raise ValueError(f"{path}: changed multilingual overlay fragment at {offset}")
            text = text[:offset] + previous + text[offset + len(published):]
        if digest(text) != overlay["before_sha256"]:
            raise ValueError(f"{path}: multilingual overlay did not recover its exact preimage")
    for offset, published, previous in reversed(REVISIONS.get(rel, [])):
        if text[offset:offset + len(published)] != published:
            raise ValueError(f"{path}: the approved publication wording was changed")
        text = text[:offset] + previous + text[offset + len(published):]
    return text


class LanguageSurface(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.alternates = {}
        self.canonicals = []
        self.lang_switches = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and a.get("rel") == "canonical":
            self.canonicals.append(a.get("href"))
        if tag == "link" and a.get("rel") == "alternate" and a.get("hreflang"):
            lang = a["hreflang"]
            if lang in self.alternates:
                raise ValueError(f"duplicate hreflang link for {lang}")
            self.alternates[lang] = a.get("href")
        if tag == "a" and a.get("hreflang"):
            self.lang_switches.append((a["hreflang"], a.get("href", "")))


def validate_live_alternates(id_url, historical):
    """Check all *current* editions against the registry and old stable targets."""
    items = json.loads((ROOT / "articles/research-index.json").read_text())["items"]
    matching = [rec for rec in items if rec.get("indonesian_url") == id_url]
    assert len(matching) == 1, (id_url, "unique Indonesian registry entry")
    item = matching[0]
    routes = {lang: item[LOCALE_URL_FIELDS[lang]] for lang in item["languages"]}
    expected = dict(routes, **{"x-default": historical["x-default"]})
    assert expected["x-default"] in routes.values(), (id_url, "canonical x-default")
    assert all(expected.get(k) == v for k, v in historical.items()), (id_url, "historical alternate changed")
    for lang, url in routes.items():
        parsed = urlsplit(url)
        assert f"{parsed.scheme}://{parsed.netloc}" == HOST and not (parsed.query or parsed.fragment), url
        current = LanguageSurface()
        current.feed((ROOT / parsed.path.lstrip("/") / "index.html").read_text())
        assert current.canonicals == [url], (id_url, lang, "canonical drift")
        assert current.alternates == expected, (id_url, lang, "live alternate map drift")
        for target_language, destination in routes.items():
            assert any(
                hreflang == target_language and urljoin(url, href) == destination
                for hreflang, href in current.lang_switches
            ), (id_url, lang, target_language, "visible language destination missing")
