"""Exact author-directed withdrawal overlays.

Keep the historical publication immutable; only apply exact reviewed ranges
to pinned original Git blobs before comparing current article content.
"""
import hashlib
import json
from pathlib import Path
import re
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
PLAN_FILES = ("manuscript-withdrawal-batch1.json", "manuscript-withdrawal-batch2.json", "manuscript-withdrawal-batch3.json")
PLANS = [json.loads((ROOT / "tools" / name).read_text(encoding="utf-8")) for name in PLAN_FILES]
PAGES = {}
for plan in PLANS:
    assert not (PAGES.keys() & plan["pages"].keys()), "overlapping withdrawal page plans"
    PAGES.update(plan["pages"])

def git_blob(text):
    raw = text.encode("utf-8")
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()

def apply_checked(raw, spec):
    assert git_blob(raw) == spec["blob"], "withdrawal original blob mismatch"
    patches = spec["patches"]
    assert patches and all(0 <= start < end <= len(raw) for start, end, _ in patches)
    assert all(a[1] <= b[0] for a, b in zip(patches, patches[1:])), "overlapping withdrawal patches"
    for start, end, replacement in reversed(patches):
        raw = raw[:start] + replacement + raw[end:]
    return raw

def historical_page(root, rel):
    raw = (root / rel).read_text(encoding="utf-8")
    if rel in PAGES:
        raw = apply_checked(raw, PAGES[rel]["historical"])
    return BeautifulSoup(raw, "html.parser")

def norm(text):
    return re.sub(r"\s+", " ", text).strip()

def verify_search_derivatives(candidate=ROOT):
    indexes = {}
    count = 0
    checked = set()
    for plan in PLANS:
        for path, spec in plan["search"].items():
            if path not in indexes:
                indexes[path] = json.loads((candidate/path).read_text(encoding="utf-8"))
            index = indexes[path]
            routes = spec["routes"] if "routes" in spec else [{"route":spec["route"],"expected":spec["expected"]}]
            assert routes, (path, "missing withdrawal derivatives")
            for route in routes:
                entries = index[route["route"]]
                page = BeautifulSoup((candidate/route["route"].lstrip("/")/"index.html").read_text(encoding="utf-8"), "html.parser")
                for item in route["expected"]:
                    key = (path, route["route"], item["id"])
                    assert key not in checked, (path, item["id"], "duplicate withdrawal derivative")
                    checked.add(key)
                    matching = [row for row in entries if row[0] == item["id"]]
                    assert matching == [[item["id"], item["text"]]], (path, item["id"], "withdrawal search derivative drift")
                    el = page.find(id=item["id"])
                    assert el is not None, (path, item["id"], "missing original search anchor")
                    assert norm(el.get_text()) == norm(item["text"]), (path, item["id"], "search entry differs from article")
                    count += 1
    print(f"MANUSCRIPT_WITHDRAWAL: {len(PAGES)} language editions, {count} search entries, unchanged anchors")

if __name__ == "__main__":
    verify_search_derivatives()
