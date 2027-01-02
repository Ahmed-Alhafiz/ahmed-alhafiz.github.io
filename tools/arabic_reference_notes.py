"""Replay R11-04 and S02-link after S02, preserving the original notes and links."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T00:11:55Z"
LOVE = "articles/love-magic-reconciliation-ruling/index.html"
FIRE = "articles/iron-fire-light-matter-energy/index.html"
DATES = {
    LOVE: "2026-10-27T01:23:25+01:00",
    FIRE: "2027-01-01T23:10:39Z",
}
# Science 394 (6829), eaeo7900. Only experiment 4 is affected.
NOTE = "وأوضحت المجلة في تصحيح نُشر عام ٢٠٢٦ أن مشاركًا في التجربة الرابعة استُبعد لأنه لم يُكمل مهمّة استرجاع موقف من ذاكرته. وعند إدراج إجاباته لم يعد الفرق بين المجموعتين دالًّا إحصائيًا في متوسّط عدد الأشكال التي رآها المشاركون بين نقاط عشوائية. وبقي الفرق دالًّا في نسبة مَن رأوا شكلًا واحدًا على الأقل، وفي تقدير احتمال وجود مؤامرة. وذكر التصحيح أن استنتاج الباحثين الأساسي لم يتغيّر."
ERRATUM = "https://pubmed.ncbi.nlm.nih.gov/43165693/"
TABARI = "https://quran.ksu.edu.sa/tafseer/tabary/sura56-aya73.html"
UNIVERSITY = "https://business.columbia.edu/faculty/research/lacking-control-increases-illusory-pattern-perception"
START = "https://quran.ksu.edu.sa/tafseer/tabary/sura56-aya71.html"
ADDITIONS = {
    LOVE: (
        ' تصحيح المجلة، ١٠ ديسمبر ٢٠٢٦. <bdi dir="ltr">Science 394(6829), eaeo7900. '
        'DOI: 10.1126/science.aeo7900</bdi>. '
        f'<a href="{ERRATUM}" target="_blank" rel="noopener noreferrer">سجل التصحيح في PubMed</a>.'
    ),
    FIRE: (
        f' <a href="{TABARI}" target="_blank" rel="noopener noreferrer">'
        'تفسير الطبري للآية ٧٣ من سورة الواقعة ومعنى «المُقْوِين»</a>.'
    ),
}


def revise(rel, original):
    if rel not in ADDITIONS:
        return
    if rel == LOVE:
        ref = original.main.find("li", id="ref-4")
        assert ref.find("a", href=UNIVERSITY) and not ref.find("a", href=ERRATUM)
        anchor, = original.main.find_all("a", href="#ref-4")
        node = anchor.parent.previous_sibling
        assert node.endswith("ومنها تكوّن اعتقادات خرافية. ")
        node.replace_with(node + NOTE + " ")
    else:
        source, = original.main.find_all("a", href=START)
        ref = source.find_parent("li")
        assert ref.get_text().endswith("إيراء النار والتذكرة والمتاع.")
        assert not ref.find("a", href=TABARI)
    ref.extend(list(BeautifulSoup(ADDITIONS[rel], "html.parser").contents))


def schema(rel, records):
    if rel not in DATES:
        return records
    url = "https://ahmedalhafiz.com/" + rel.removesuffix("index.html")
    item = records[url + "#article"]
    assert item["dateModified"] == (DATES[rel][:10] if rel == LOVE else DATES[rel]), rel
    item["dateModified"] = STAMP
    citations = item["citation"]
    previous, link = (UNIVERSITY, ERRATUM) if rel == LOVE else ("https://quran.com/56/71-73", TABARI)
    assert citations.count(previous) == 1 and link not in citations, rel
    citations.insert(citations.index(previous) + 1, link)
    return records
