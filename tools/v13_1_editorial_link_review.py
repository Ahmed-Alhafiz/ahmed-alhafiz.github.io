#!/usr/bin/env python3
"""Read-only same-language editorial graph review for V13.1."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://ahmedalhafiz.com"
ROUTE = re.compile(r"/(?:(?:en|de|id)/)?(?:articles|guides)/[^/]+/")
PAIRS = [
    ("/articles/bayah-in-islam/", "/articles/wala-bara-in-islam/"),
    ("/articles/quran-science-method-evidence/", "/articles/how-concepts-form-adam-names-scientific-models/"),
    ("/de/articles/quran-science-method-evidence/", "/de/articles/how-concepts-form-adam-names-scientific-models/"),
    ("/en/articles/magic-with-personal-photo/", "/en/articles/shams-al-maarif-truth-reading-ruling/"),
    ("/en/articles/fear-physical-symptoms-umm-abbas/", "/en/guides/arabic-psychological-horror/"),
    ("/id/articles/mukjizat-ilmiah-al-quran-bukti-dan-tafsir/", "/id/articles/bagaimana-konsep-terbentuk/"),
    ("/id/articles/gejala-fisik-karena-takut/", "/id/guides/horor-psikologis-novel-arab/"),
]
LABELS = [
    ("/en/articles/marib-dam-sayl-al-arim/", "/en/articles/civilization-knowledge-justice-collapse/", "why civilizations collapse"),
    ("/en/articles/quran-day-thousand-fifty-thousand-years-relativity/", "/en/articles/six-days-creation-cosmic-time/", "A separate article on the six days"),
]

def locale(path):
    part = path.split("/")[1]
    return part if part in {"en", "de", "id"} else "ar"

def read(path, ref=None):
    if ref:
        return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)
    return (ROOT / path).read_bytes()

def collect(ref=None):
    xml = ElementTree.fromstring(read("sitemap.xml", ref))
    paths = {urlsplit(n.text.strip()).path for n in xml.findall(".//{*}loc")
             if n.text and ROUTE.fullmatch(urlsplit(n.text.strip()).path)}
    inbound = defaultdict(set)
    docs = {}
    for source in sorted(paths):
        soup = BeautifulSoup(read(source.lstrip("/") + "index.html", ref), "html.parser")
        assert soup.html.get("lang") == locale(source), source
        main = soup.select_one("main")
        assert main is not None, source
        if not ref and source in {x[0] for x in PAIRS+LABELS}:
            docs[source] = main
        for anchor in main.select("a[href]"):
            if {"prev", "after"}.intersection(anchor.get("class", [])):
                continue
            url = urlsplit(urljoin(ORIGIN + source, anchor["href"]))
            if url.scheme not in {"https", "http"} or url.hostname != "ahmedalhafiz.com":
                continue
            target = unquote(url.path).removesuffix("index.html")
            if target != source and target in paths and locale(target) == locale(source):
                inbound[target].add(source)
    return paths, inbound, docs

def report(paths, inbound):
    low = [p for p in sorted(paths) if len(inbound[p]) <= 1]
    return {"reading_pages": len(paths), "one_or_zero": len(low),
            "zero": sum(not inbound[p] for p in low),
            "low": [{"path": p, "sources": sorted(inbound[p])} for p in low]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    old_paths, old, _ = collect(args.base)
    paths, new, docs = collect()
    assert paths == old_paths, "reading route set changed"
    removed = {(s,t) for t in paths for s in old[t]-new[t]}
    added = {(s,t) for t in paths for s in new[t]-old[t]}
    assert not removed, f"existing editorial referrals removed: {removed}"
    assert set(PAIRS) <= added, f"missing planned additions: {set(PAIRS)-added}"
    rows = []
    for source, target in PAIRS:
        entries = docs[source].select(f'a.entry[href="{target}"]')
        assert len(entries) == 1 and entries[0].select_one("h3").get_text(strip=True), (source,target)
        rows.append({"source": source, "target": target, "before": len(old[target]), "after": len(new[target])})
    for source, target, label in LABELS:
        matches = [a for a in docs[source].select(f'a[href="{target}"]') if a.get_text(strip=True)==label]
        assert len(matches)==1 and matches[0].get("lang")=="en" and matches[0].get("hreflang")=="en", source
    result = {"before": report(old_paths,old), "after": report(paths,new), "pairs": rows,
              "added": sorted(added), "removed": sorted(removed), "english_labels": len(LABELS)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("V13_1_GRAPH",json.dumps({k:{a:b for a,b in result[k].items() if a!="low"} for k in ("before","after")},ensure_ascii=False))
    print("V13_1_LINKS",json.dumps(rows,ensure_ascii=False))
    print("V13_1_ENGLISH_LABELS",len(LABELS))

if __name__ == "__main__":
    main()
