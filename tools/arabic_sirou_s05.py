"""Replay R18's three S05 edits on the two archived Arabic pages."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T11:11:06Z"
JUSTICE = "articles/injustice-fall-of-states-quran-history/index.html"
CIVILIZATION = "articles/civilization-knowledge-justice-collapse/index.html"
DATES = {
    JUSTICE: "2026-10-15T00:00:00+02:00",
    CIVILIZATION: "2026-09-27T00:00:00+02:00",
}
PASSAGES = (
    ("والترف حين يتحول إلى خروج منضبط عن الحق",
     "والترف حين يقترن بالفسق والخروج عن الحق"),
    ("بصيغة الفعل المستمر؛ سلامة المجتمع",
     "دالًّا على قيامهم بالإصلاح؛ فسلامة المجتمع"),
)
CAMBRIDGE = ("https://www.cambridge.org/core/journals/annales-histoire-sciences-sociales/"
             "article/etat-et-irrigation-en-egypte-antique/AA22F009BDD39BDF2287A391781D88E9")
PERSEE = "https://www.persee.fr/doc/ahess_0395-2649_2002_num_57_3_280067"


def revise(rel, original):
    if rel == JUSTICE:
        for old, new in PASSAGES:
            node, = original.main.find_all(string=lambda s: s and old in s)
            assert node.parent.name == "p" and node.count(old) == 1
            node.replace_with(node.replace(old, new))
    elif rel == CIVILIZATION:
        # The printed title and byline follow Persée p. 611. Both records identify the same DOI.
        entry = original.main.select_one("ol.references > li")
        assert entry.get_text() == (
            "Juan Carlos Moreno García (2002), “État et irrigation en Égypte antique,” "
            "Annales. Histoire, Sciences Sociales, 57(3): المصدر الأصلي"
        )
        link, = entry.find_all("a")
        assert link["href"] == CAMBRIDGE
        entry.replace_with(BeautifulSoup(
            '<li><bdi dir="ltr" lang="fr">Manning, J. G. (2002). '
            f'<a href="{PERSEE}" target="_blank" rel="noopener noreferrer">Irrigation et État en Égypte antique</a>. '
            '<em>Annales. Histoire, Sciences Sociales</em>, 57(3), 611–623. '
            f'<a href="{CAMBRIDGE}" target="_blank" rel="noopener noreferrer">DOI 10.3406/ahess.2002.280067</a>.'
            '</bdi></li>', "html.parser").li)


def schema(rel, records):
    if rel in DATES:
        item = records["https://ahmedalhafiz.com/" + rel.removesuffix("index.html") + "#article"]
        assert item["dateModified"] == DATES[rel][:10]
        item["dateModified"] = STAMP
    return records
