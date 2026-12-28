"""Reproduce the dated editorial changes on the immutable publication record.

Use the withdrawal merge times and dates for the reading and guide revisions,
never the date a build is run. Generic layout edits are not article revisions.
"""
from pathlib import Path
import json
import os
import re
import subprocess

from bs4 import BeautifulSoup

from manuscript_withdrawal_integrity import PLANS

ORIGIN = "https://ahmedalhafiz.com/"
# Editorial commits for PRs 314, 316 and 317, in PLAN_FILES order.
TIMES = ("2026-12-25T16:45:15Z", "2026-12-25T16:59:37Z", "2026-12-25T17:09:12Z")
REVISIONS = {
    ORIGIN + rel.removesuffix("index.html"): stamp
    for plan, stamp in zip(PLANS, TIMES, strict=True)
    for rel in plan["pages"]
}
assert len(REVISIONS) == 57
# Original PDFs retained. Both Arabic landing pages now also carry the studies.
REVISIONS.update({
    ORIGIN + "articles/bayah-in-islam/": "2026-12-26T13:52:00Z",
    ORIGIN + "articles/battle-of-ayn-jalut/": "2026-12-26T13:52:00Z",
})
assert len(REVISIONS) == 59
REVISIONS[ORIGIN + "guides/arabic-psychological-horror/"] = "2026-12-26T13:57:00Z"
REVISIONS.update({
    ORIGIN + "en/articles/memory-gaps-unremembered-actions/": "2026-12-27T00:01:00Z",
    ORIGIN + "en/articles/river-civilizations-water-state/": "2026-12-27T00:01:00Z",
})
assert len(REVISIONS) == 62
# Revised Arabic reading, original publication retained.
REVISIONS[ORIGIN + "articles/found-talisman-paper-what-to-do/"] = "2026-12-28T01:13:04Z"
FEEDS = {
    Path(prefix + "articles/feed." + suffix)
    for prefix in ("", "de/", "en/", "id/") for suffix in ("xml", "json")
}
DE_BAGHDAD = ORIGIN + "de/articles/fall-von-bagdad-1258-ibn-al-alqami/"


def expected_articles(rel, original):
    """Apply the exact approved field to the *historical* Article, never to the candidate."""
    url = ORIGIN + rel.removesuffix("index.html")
    if url not in REVISIONS:
        return original
    key = url + "#article"
    assert set(original) == {key} and original[key]["url"] == url, rel
    assert original[key]["dateModified"][:10] < REVISIONS[url][:10], rel
    return {key: {**original[key], "dateModified": REVISIONS[url]}}


def expected_record(rel, original):
    """Keep byte-for-byte protection, including all publication times and entry order."""
    if rel not in FEEDS:
        return original
    source = original.decode("utf-8")
    seen = set()
    if rel.suffix == ".json":
        feed = json.loads(source)

        def serialize():
            return json.dumps(feed, indent=2, ensure_ascii=False) + "\n"

        assert serialize() == source, (rel, "unknown historical JSON serialization")
        for item in feed["items"]:
            url = item["url"]
            if rel == Path("de/articles/feed.json") and url == DE_BAGHDAD:
                # The historical JSON feed copied publication time into date_modified.
                # Match the existing article schema, sitemap day and Atom entry.
                assert item["date_published"] == item["date_modified"] == "2026-09-25T00:00:00+02:00"
                item["date_modified"] = "2026-10-03T00:00:00+02:00"
            if url in REVISIONS:
                assert url not in seen and item["date_modified"][:10] < REVISIONS[url][:10], url
                seen.add(url)
                item["date_modified"] = REVISIONS[url]
        result = serialize()
    else:
        def update_entry(match):
            entry = match.group()
            url, = re.findall(r"<id>([^<]+)</id>", entry)
            if url not in REVISIONS:
                return entry
            old, = re.findall(r"<updated>([^<]+)</updated>", entry)
            assert url not in seen and old[:10] < REVISIONS[url][:10], url
            seen.add(url)
            return entry.replace(f"<updated>{old}</updated>", f"<updated>{REVISIONS[url]}</updated>")
        result = re.sub(r"<entry>.*?</entry>", update_entry, source, flags=re.S)
        header, sep, body = result.partition("<entry>")
        old, = re.findall(r"<updated>([^<]+)</updated>", header)
        latest = max(REVISIONS[url] for url in seen)
        result = header.replace(f"<updated>{old}</updated>", f"<updated>{latest}</updated>") + sep + body
    # Each locale feed contains both articles and its editorial guides.
    prefix = ORIGIN + "/".join(rel.parts[:-2])
    prefix = prefix.rstrip("/") + "/"
    assert seen == {url for url in REVISIONS
                    if url.startswith((prefix + "articles/", prefix + "guides/"))}, rel
    return result.encode("utf-8")


def main_copy(html):
    """Read the editorial surface, excluding site chrome and layout attributes."""
    doc = BeautifulSoup(html, "html.parser")
    root = doc.select_one("main .prosebody") or doc.find("main")
    if not root:
        return None
    for node in root.select("script, style, nav, footer, [aria-hidden=true]"):
        node.decompose()
    return " ".join(root.stripped_strings)


def review_lastmod(root, before):
    """Flag changed copy with an untouched sitemap date. Same-day edits can be valid."""
    from xml.etree import ElementTree as ET

    def previous(rel):
        return subprocess.check_output(["git", "show", f"{before}:{rel}"], cwd=root)

    def entries(xml):
        return {node.findtext("{*}loc"): node.findtext("{*}lastmod")
                for node in ET.fromstring(xml).findall("{*}url")}

    old = entries(previous("sitemap.xml"))
    new = entries((root / "sitemap.xml").read_bytes())
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", "--diff-filter=M", "-z", before, "--", "*index.html"],
        cwd=root, text=True,
    )
    notices = []
    for rel in filter(None, paths.split("\0")):
        if Path(rel).name != "index.html":
            continue
        url = ORIGIN + rel.removesuffix("index.html")
        if url in new and new[url] == old.get(url):
            if main_copy(previous(rel).decode()) != main_copy((root / rel).read_text(encoding="utf-8")):
                notices.append(url)
    return notices


def review_event(root):
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        return
    payload = json.loads(Path(event_path).read_text(encoding="utf-8"))
    before = payload.get("pull_request", {}).get("base", {}).get("sha") or payload.get("before")
    if before and before != "0" * 40:
        assert re.fullmatch(r"[a-f0-9]{40}", before)
        for url in review_lastmod(root, before):
            print(f"::warning::Review unchanged sitemap lastmod after main content edit: {url}")
