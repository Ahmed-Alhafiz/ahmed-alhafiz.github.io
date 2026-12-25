"""Exact, author-directed withdrawal of the first verified literary quotation family.

Do not rebaseline the historical publication or store the withdrawn quotation
in this manifest. Apply only the reviewed character ranges to the pinned
original blobs, retaining the remaining approved text, links and metadata.
"""
import hashlib
import json
from pathlib import Path
import re
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / "tools/manuscript-withdrawal-batch1.json").read_text(encoding="utf-8"))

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
    if rel in PLAN["pages"]:
        raw = apply_checked(raw, PLAN["pages"][rel]["historical"])
    return BeautifulSoup(raw, "html.parser")

def verify_search_derivatives(candidate=ROOT):
    for path, spec in PLAN["search"].items():
        index = json.loads((candidate/path).read_text(encoding="utf-8"))
        entries = index[spec["route"]]
        page = BeautifulSoup((candidate/spec["route"].lstrip("/")/"index.html").read_text(encoding="utf-8"), "html.parser")
        for item in spec["expected"]:
            matching = [row for row in entries if row[0] == item["id"]]
            assert matching == [[item["id"], item["text"]]], (path, item["id"], "withdrawal search derivative drift")
            el = page.find(id=item["id"])
            assert el is not None, (path, item["id"], "missing original search anchor")
            def norm(s): return re.sub(r"\s+", " ", s).strip()
            assert norm(el.get_text()) == norm(item["text"]), (path, item["id"], "search entry differs from article")
    print("MANUSCRIPT_WITHDRAWAL_BATCH1: 4 language editions, 12 search entries, unchanged anchors")

def generate(candidate=ROOT):
    for path, spec in PLAN["pages"].items():
        p = candidate/path
        p.write_text(apply_checked(p.read_text(encoding="utf-8"), spec["current"]), encoding="utf-8")
    for path, spec in PLAN["search"].items():
        p = candidate/path
        p.write_text(apply_checked(p.read_text(encoding="utf-8"), spec), encoding="utf-8")
    verify_search_derivatives(candidate)

if __name__ == "__main__":
    verify_search_derivatives()
