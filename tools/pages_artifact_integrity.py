#!/usr/bin/env python3
"""Check the real GitHub Pages build output, not merely the source tree.

This is a deployment boundary, not a secrecy boundary for a public GitHub
repository. Do not copy secrets into Git or assume excluded files are private.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
PUBLIC_DIRS=set("a about articles assets books data de en guides id privacy research-status".split())
PUBLIC_ROOT=set("404.html CITATION.cff CNAME ads.txt ae4f1b69f173ae5ba5583e5d1e9298e367b3c8cb9911a9ec.txt ahmed-alhafiz-author.png ahmed-alhafiz-social-card.png author.json favicon.ico favicon.png favicon.svg google904951439b331720.html index.html juhayman-cover.webp kitab-al-kutub-cover.webp llms.txt robots.txt search-ar.json search-de.json search-en.json search-id.json sirou-fi-alard-cover.webp site.webmanifest sitemap.xml umm-abbas-cover.webp".split())
INTERNAL_ROOT=set(json.loads(r'''["AGENTS.md","BRANCH_PROTECTION.md","DECISIONS.md","DEVICE_HANDOFF_PROTOCOL.md","HANDOFF.md","HANDOFF_TEMPLATE.md","LAPTOP_CREDIT_POLICY.md","PRODUCT_SPEC.md","PROJECT_CONSTITUTION.md","PROJECT_OS.json","PROJECT_STATE.json","PROJECT_STATE_TEMPLATE.json","QUALITY_GATES.md","README.md"]'''))|{'.gitignore','_config.yml','indexnow-dry-run.json','visibility-audit-local.json'}
INTERNAL_DIRS={'.github','tools','audit-reports'}
# GitHub Pages may transform a Markdown license/readme in a public asset directory.
MARKDOWN_LICENSE='assets/fonts/amiri-quran/README.md'
def digest(path):return hashlib.sha256(path.read_bytes()).digest()
def public(path):
    parts=Path(path).parts
    return (len(parts)==1 and parts[0] in PUBLIC_ROOT) or (len(parts)>1 and parts[0] in PUBLIC_DIRS)
def internal(path):
    parts=Path(path).parts
    return (len(parts)==1 and parts[0] in INTERNAL_ROOT) or parts[0] in INTERNAL_DIRS
def verify(dest):
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    tracked=[p for p in tracked if p]
    unknown=[p for p in tracked if not public(p) and not internal(p)]
    assert not unknown,('Unclassified source paths; explicit review required',unknown)
    out=[p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()]
    # Permit the Jekyll-generated license HTML only in its original public directory.
    extras=sorted(p for p in out if not public(p))
    assert not extras,('Unexpected files in deployment artifact',extras)
    assert not any((dest/x).exists() for x in INTERNAL_DIRS), 'Internal directory copied to deployment'
    for name in INTERNAL_ROOT:
        p=Path(name)
        for candidate in {name,p.with_suffix('.html').as_posix()}:
            assert not (dest/candidate).exists(),('Internal root file published',candidate)
    checked=0
    for p in tracked:
        if not public(p):continue
        source=ROOT/p;built=dest/p
        if p==MARKDOWN_LICENSE:
            assert built.is_file() or built.with_suffix('.html').is_file(),('Missing public font license',p)
            continue
        assert built.is_file(),('Missing public file',p)
        assert digest(source)==digest(built),('Unexpected change in public asset',p)
        checked+=1
    urls=[e.text for e in ET.parse(dest/'sitemap.xml').getroot().findall('{*}url/{*}loc')]
    assert len(urls)==len(set(urls))
    for url in urls:
        assert url.startswith('https://ahmedalhafiz.com/')
        path=urlsplit(url).path
        file=dest/path.lstrip('/')/'index.html' if path.endswith('/') else dest/path.lstrip('/')
        assert file.is_file(),('Missing canonical route',path)
    print('PAGES_ARTIFACT_BOUNDARY',json.dumps({'public_files_byte_equal':checked,'sitemap_urls':len(urls),'unexpected_public_files':len(extras),'internal_paths_published':0,'built_files':len(out)}),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('destination',type=Path);a=p.parse_args()
    verify(a.destination.resolve())
