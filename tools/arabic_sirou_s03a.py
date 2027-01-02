"""Replay the two S03a changes on the archived Arabic Adam article only."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T02:11:28Z"
ADAM = "articles/adam-all-languages-origin-language/index.html"
DATES = {ADAM: "2026-10-15T00:00:00+02:00"}

# R14-01. Al-Tabari on al-Baqarah 31, following report 660.
BEFORE = "ثم يرجح المفسر بما يراه أنسب للسياق واللسان."
AFTER = "ورجّح الطبري أن المراد أسماء ذرية آدم وأسماء الملائكة، مستدلًّا بضمير الجمع في قوله تعالى ﴿ثُمَّ عَرَضَهُمْ﴾، وأجاز من جهة اللسان أن تشمل الأسماء سائر المخلوقات."

# R14-02. Preserve the publisher's destination and add the issue record.
PUBLISHER = "https://royalsocietypublishing.org/rstb/article/377/1843/20200319/108797/Cumulative-cultural-evolution-population-structure"
PUBMED = "https://pubmed.ncbi.nlm.nih.gov/34894728/"
OLD_TITLE = "Kirby et al. (2022), Cumulative Cultural Evolution and Language"
TITLE = "Cumulative cultural evolution, population structure and the origin of combinatoriality in human language"
REFERENCE = (
    '<bdi dir="ltr" lang="en">Kirby, S., &amp; Tamariz, M. (2022). '
    f'<a href="{PUBLISHER}" rel="noopener noreferrer" target="_blank">{TITLE}</a>. '
    'Philosophical Transactions of the Royal Society B, 377(1843), 20200319. '
    'DOI: 10.1098/rstb.2020.0319. '
    f'<a href="{PUBMED}" rel="noopener noreferrer" target="_blank">PubMed</a>.</bdi>'
)


def revise(rel, original):
    if rel != ADAM:
        return
    node, = original.main.find_all(string=lambda s: s and BEFORE in s)
    assert node.count(BEFORE) == 1 and AFTER not in node
    node.replace_with(node.replace(BEFORE, AFTER))
    link, = original.main.find_all("a", href=PUBLISHER)
    ref = link.find_parent("li")
    assert ref == ref.parent.find_all("li", recursive=False)[8]
    assert ref.get_text() == OLD_TITLE + "." and not original.main.find("a", href=PUBMED)
    ref.clear()
    ref.append(BeautifulSoup(REFERENCE, "html.parser").bdi)


def schema(rel, records):
    if rel == ADAM:
        item = records["https://ahmedalhafiz.com/" + ADAM.removesuffix("index.html") + "#article"]
        assert item["dateModified"] == DATES[rel][:10]
        item["dateModified"] = STAMP
        citations = item["citation"]
        assert citations[8] == PUBLISHER and PUBMED not in citations
        citations.insert(9, PUBMED)
    return records
