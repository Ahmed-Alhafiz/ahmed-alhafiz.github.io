"""Replay the three approved S07 corrections on the archived Arabic originals."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T16:10:06Z"
WRITING = "articles/writing-changed-human-history/index.html"
WATER = "articles/water-life-molecular-properties/index.html"
IRON = "articles/anzalna-iron-meteorites/index.html"
DATES = {
    WRITING: "2026-10-15T00:00:00+02:00",
    WATER: "2026-12-25T17:09:12Z",
    IRON: "2026-09-27T00:00:00+02:00",
}
PMC = "https://pmc.ncbi.nlm.nih.gov/articles/PMC8579038/"
PUBMED = "https://pubmed.ncbi.nlm.nih.gov/30410971/"
REFERENCE = (
    '<li><bdi dir="ltr" lang="en">Hohol, M., Wołoszyn, K., &amp; Brożek, B. (2021). '
    f'<a href="{PMC}" rel="noopener noreferrer" target="_blank">'
    'Making Cognitive Niches Explicit: On the Importance of External Cognitive Representations '
    'in Accounting for Cumulative Culture</a>. <em>Frontiers in Integrative Neuroscience</em>, 15, 734930. '
    '<a href="https://doi.org/10.3389/fnint.2021.734930" rel="noopener noreferrer" target="_blank">'
    'DOI 10.3389/fnint.2021.734930</a></bdi></li>'
)


def revise(rel, original):
    if rel == WRITING:
        entries = original.main.select("ol.references > li")
        assert len(entries) == 20
        entry = entries[8]
        link, = entry.find_all("a")
        assert link["href"] == PMC
        assert " ".join(entry.text.split()) == "Hohol et al. (2021), Cognitive Artifacts and Cumulative Culture."
        entry.replace_with(BeautifulSoup(REFERENCE, "html.parser").li)
    elif rel == WATER:
        old = "دراسة\nآلية لناقل غشائي واحد"
        node, = original.main.find_all(string=old)
        assert node.parent.name == "a" and node.parent["href"] == PUBMED
        node.replace_with("دراسة اعتمدت على المحاكاة الجزيئية لناقل غشائي محدد")
    elif rel == IRON:
        old = "لا يستخدم الكتاب المقبل دليلًا"
        node, = original.main.find_all(string=lambda s: s and old in s)
        assert node.parent.name == "p" and node.count(old) == 1
        node.replace_with(node.replace(old, "لا يستخدم الكتاب دليلًا"))


def schema(rel, records):
    if rel in DATES:
        item = records["https://ahmedalhafiz.com/" + rel.removesuffix("index.html") + "#article"]
        assert item["dateModified"] == (DATES[rel] if rel == WATER else DATES[rel][:10])
        item["dateModified"] = STAMP
    return records
