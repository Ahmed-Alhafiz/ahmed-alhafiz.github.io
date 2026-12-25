#!/usr/bin/env python3
"""Read-only comparison of a redesign with its protected Git base.
Reports exact unit drift, normalized differences, missing reading blocks,
metadata drift, and link/anchor issues. It never rewrites approved hashes.
"""
import argparse
import collections
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess
import unicodedata
from urllib.parse import urljoin, urlsplit, unquote

from bs4 import BeautifulSoup
from book_synopsis_integrity import allowed_id_synopsis
from author_surface_integrity import approved_contact_change

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://ahmedalhafiz.com"
UNIT_ATTRS = ("data-unit", "data-support-unit", "data-supplement")
BLOCKS = "p,h1,h2,h3,h4,h5,li,blockquote,figcaption,dt,dd,th,td"
ISSUES = collections.defaultdict(list)
COUNTS = collections.Counter()

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)

def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()

def compact(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s))

def raw_text(el):
    return el.get_text()

def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def issue(kind, path, **details):
    ISSUES[kind].append({"path": path, **details})

def units(soup, path, side):
    out = {}
    for attr in UNIT_ATTRS:
        for el in soup.select(f"[{attr}]"):
            key = (attr, el[attr])
            if key in out:
                issue("duplicate_unit", path, side=side, attr=attr, unit=el[attr])
            out[key] = el
    return out

@lru_cache(maxsize=None)
def arabic_destination(href):
    u = urlsplit(urljoin(ORIGIN, href))
    if u.scheme != "https" or u.netloc != "ahmedalhafiz.com":
        return False
    if re.match(r"^/(?:id|de|en)(?:/|$)", u.path):
        return False
    target = ROOT / unquote(u.path).lstrip("/")
    if target.is_dir():
        target = target / "index.html"
    try:
        if not target.resolve().is_relative_to(ROOT.resolve()) or target.suffix != ".html":
            return False
        page = BeautifulSoup(target.read_bytes(), "html.parser")
        return page.html is not None and page.html.get("lang") == "ar"
    except (OSError, ValueError):
        return False


def annotation_copy(el):
    # Exclude only the approved localized label on a real Arabic destination.
    # All other content and links remain subject to the original comparisons.
    copy = BeautifulSoup(str(el), "html.parser")
    for marker in copy.select("span.destination"):
        if marker.get_text(strip=True) != "Dalam bahasa Arab":
            continue
        if marker.get("lang") != "id" or marker.get("dir") != "ltr":
            continue
        link = marker.find_parent("a")
        if link is None or link.get("hreflang") != "ar":
            continue
        if arabic_destination(link.get("href", "")):
            marker.decompose()
    return copy


def annotated_text(el):
    return annotation_copy(el).get_text()


def blocks(soup, old):
    if old:
        # The previous reader templates differ across the four languages.
        root = soup.select_one(".article-body, .translation, article.article-shell")
        if root is None:
            root = soup.select_one("main")
    else:
        root = soup.select_one(".prosebody")
        if root is None:
            root = soup.select_one("main")
    if root is None:
        return []
    out = []
    for el in root.select(BLOCKS):
        if el.find_parent("dialog", id="passage"):
            continue
        # Avoid counting nested list/table elements twice and retain source
        # material in warnings, figures, references and related sections.
        if el.select_one(BLOCKS):
            continue
        t = compact(raw_text(el))
        if t:
            out.append((el.name, t))
    return out

def route(path):
    return "/" + path.removesuffix("index.html")

def urlkey(value, path):
    u = urlsplit(urljoin(ORIGIN + route(path), value))
    if u.netloc not in ("ahmedalhafiz.com", "www.ahmedalhafiz.com"):
        return None
    return (unquote(u.path), u.query, unquote(u.fragment))

def jsonld(soup):
    data = []
    for el in soup.select('script[type="application/ld+json"]'):
        v = json.loads(el.string or el.get_text())
        data.extend(v.get("@graph", [v]) if isinstance(v, dict) else v)
    return {n["@id"]: n for n in data if isinstance(n, dict) and "@id" in n}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = git("rev-parse", args.base + "^{commit}").decode().strip()
    head = git("rev-parse", "HEAD").decode().strip()
    old_paths = set(git("ls-tree", "-r", "--name-only", "-z", base).decode().split("\0")) - {""}
    new_paths = set(git("ls-files", "-z").decode().split("\0")) - {""}
    html_paths = sorted(p for p in old_paths | new_paths if p.endswith(".html") and not p.startswith(".github/"))
    docs = {}
    for path in html_paths:
        if path not in old_paths or path not in new_paths:
            issue("page_set_drift", path, old=path in old_paths, new=path in new_paths)
            continue
        old = BeautifulSoup(git("show", f"{base}:{path}"), "html.parser")
        new = BeautifulSoup((ROOT / path).read_bytes(), "html.parser")
        docs[path] = new
        COUNTS["pages"] += 1
        a, b = units(old, path, "base"), units(new, path, "head")
        COUNTS["approved_units"] += len(a)
        for key, node in a.items():
            if key not in b:
                if approved_contact_change(path,key,raw_text(node),None):
                    COUNTS["author_approved_contact_withdrawals"] += 1
                    continue
                issue("missing_unit", path, attr=key[0], unit=key[1], tag=node.name,
                      href=node.find("a").get("href") if node.find("a") else None)
                continue
            before, after = raw_text(node), raw_text(b[key])
            if before == after:
                COUNTS["exact_units"] += 1
            elif approved_contact_change(path,key,before,after):
                COUNTS["author_approved_contact_updates"] += 1
            elif allowed_id_synopsis(path,key,before,after):
                COUNTS["author_approved_synopsis_updates"] += 1
            elif norm(before) == norm(after):
                issue("whitespace_unit", path, attr=key[0], unit=key[1])
            elif norm(before) == norm(annotated_text(b[key])):
                issue("destination_annotation_unit", path, attr=key[0], unit=key[1])
            else:
                issue("changed_unit", path, attr=key[0], unit=key[1],
                      before_sha=digest(before), after_sha=digest(after),
                      before_chars=len(before), after_chars=len(after))
        for key in b.keys() - a.keys():
            issue("new_unit", path, attr=key[0], unit=key[1])
        if re.match(r"^(?:(?:en|de|id)/)?(?:articles|guides)/[^/]+/index\.html$", path):
            COUNTS["reading_pages"] += 1
            before = blocks(old, True)
            after = blocks(new, False)
            # Metadata and original reading aids can move into actual dialogs.
            # Exact matching across the whole page is a separate, weaker test.
            all_visible = compact(new.get_text())
            new_counter = collections.Counter(t for _, t in after)
            without_labels = collections.Counter(t for _, t in blocks(annotation_copy(new), False))
            COUNTS["old_reading_blocks"] += len(before)
            for tag, t in before:
                if new_counter[t]:
                    new_counter[t] -= 1
                    without_labels[t] -= 1
                    COUNTS["same_reading_blocks"] += 1
                elif t in all_visible:
                    COUNTS["relocated_or_restructured_blocks"] += 1
                elif without_labels[t] > 0:
                    # Consume the exact old block from the candidate block
                    # inventory after only verified destination labels were removed.
                    without_labels[t] -= 1
                    COUNTS["reading_blocks_with_destination_annotation"] += 1
                else:
                    issue("reading_block_difference", path, tag=tag, chars=len(t), sha=digest(t))
        for name in ("canonical",):
            old_links = [n.get("href") for n in old.select(f'link[rel="{name}"]')]
            new_links = [n.get("href") for n in new.select(f'link[rel="{name}"]')]
            if old_links != new_links:
                issue("canonical_drift", path, before=old_links, after=new_links)
        old_alt = {x.get("hreflang"): x.get("href") for x in old.select("link[rel=alternate][hreflang]")}
        new_alt = {x.get("hreflang"): x.get("href") for x in new.select("link[rel=alternate][hreflang]")}
        if old_alt != new_alt:
            issue("hreflang_drift", path, before=old_alt, after=new_alt)
        try:
            jold, jnew = jsonld(old), jsonld(new)
            for k, node in jold.items():
                if node.get("@type") in ("Article", "ScholarlyArticle", "Book", "Dataset"):
                    if k not in jnew:
                        issue("schema_node_missing", path, node=k)
                        continue
                    for prop in ("headline", "name", "citation", "translationOfWork", "author", "datePublished", "dateModified", "mainEntityOfPage"):
                        if node.get(prop) != jnew[k].get(prop):
                            issue("schema_field_drift", path, node=k, field=prop)
        except Exception as exc:
            issue("schema_parse_error", path, error=str(exc))
        for el in new.select("details"):
            children = [x for x in el.contents if str(x).strip() and getattr(x, "name", None) != "summary"]
            if not children:
                issue("empty_details", path, element_id=el.get("id"))
    for path, soup in docs.items():
        ids = collections.Counter(x["id"] for x in soup.select("[id]"))
        for k, n in ids.items():
            if n > 1:
                issue("duplicate_id", path, element_id=k)
        for el in soup.select("a[href]"):
            h = el["href"]
            k = urlkey(h, path)
            if k is None:
                continue
            COUNTS["internal_links"] += 1
            dest, _, fragment = k
            rel = dest.lstrip("/")
            target = rel if rel in new_paths else rel.rstrip("/") + "/index.html"
            if dest == "/":
                target = "index.html"
            if target not in new_paths:
                issue("missing_internal_target", path, href=h)
            elif fragment and target in docs and not fragment.startswith(":~:text="):
                if not docs[target].find(id=fragment) and not docs[target].find("a", attrs={"name": fragment}):
                    issue("missing_internal_fragment", path, href=h)
    result = {"base": base, "head": head, "counts": dict(COUNTS),
              "removed_paths": sorted(old_paths-new_paths), "added_paths_count": len(new_paths-old_paths),
              "issues": dict(ISSUES)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PARITY_COUNTS", json.dumps(result["counts"], ensure_ascii=False))
    print("PARITY_ISSUE_COUNTS", json.dumps({k:len(v) for k,v in ISSUES.items()}, ensure_ascii=False))
    for k in ("missing_unit", "changed_unit", "reading_block_difference", "empty_details"):
        grouped = collections.Counter(x["path"] for x in ISSUES[k])
        print("PARITY_PATHS", k, json.dumps(grouped, ensure_ascii=False))
    for k in ("missing_unit", "empty_details", "missing_internal_target", "missing_internal_fragment"):
        for x in ISSUES[k][:120]:
            print("PARITY_ISSUE", k, json.dumps(x, ensure_ascii=False))
    if any(ISSUES[k] for k in ("missing_unit","changed_unit","duplicate_unit","reading_block_difference","page_set_drift","canonical_drift","hreflang_drift","schema_node_missing","schema_field_drift","schema_parse_error","empty_details","duplicate_id","missing_internal_target","missing_internal_fragment")):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
