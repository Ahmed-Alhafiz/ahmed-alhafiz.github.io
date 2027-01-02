"""Replay R08-04 to R08-06 only for the Arabic Ma'rib article."""
import json

from bs4 import BeautifulSoup

STAMP = "2027-01-02T06:13:44Z"
MARIB = "articles/marib-dam-sayl-al-arim/index.html"
URL = "https://ahmedalhafiz.com/articles/marib-dam-sayl-al-arim/"
DATES = {MARIB: "2026-09-27T00:00:00+02:00"}
OLD = "https://doi.org/10.1006/jasc.2000.0518"
PUBLISHER = "https://www.sciencedirect.com/science/article/pii/S0305440399905186"
OLD_LABEL = "Brunner, Dating the Ancient Dam of Ma'rib, Journal of Archaeological Science"
TITLE = "Dating the Ancient Dam of Ma'rib (Yemen)"
AUTHOR = "Vincenzo M. Francaviglia (2000). "
DETAILS = ". Journal of Archaeological Science, 27(7), 645–653. DOI 10.1006/jasc.1999.0518."

# Francaviglia, pp. 651–653 (AA27396, southern sluice). Vogt, 10.34780/f7ge-f0u9 (northern sluice).
PASSAGES = (
    (
        "توجد كذلك دراسات للتأريخ بالكربون المشع والرواسب ترى أن تراكم الطمي وتراجع أهمية الموقع في طرق التجارة أسهما في ضعف النظام الهيدروجيولوجي.",
        "وأرّخ فرانكافيليا بالكربون المشع قطع فحم من طمي الحوض. وفي ملخّص دراسته نسب رواسب المرحلة الأخيرة من نشاط السد إلى ما بين مطلع القرن الأول الميلادي وأواخر القرن الثالث. "
        "أما أحدث عيّنة فحم فعُثر عليها قرب المأخذ الجنوبي، وامتدّ نطاق تأريخها بعد المعايرة من سنة 255 إلى سنة 406م. "
        "وهنا يظهر الفرق بين تاريخ العيّنة وتاريخ المنشأة. فقد أُصلح المأخذ الشمالي سنة 548م. فلا يحدّد عمر الفحم وحده متى توقف السد عن العمل، ولا متى وقع سيل العرم. "
        "واحتمل الباحث أن يكون الحتّ قد أزال آثارًا أحدث، ورجّح أن تراكم الطمي وتراجع أهمية مأرب على طريق القوافل أسهما في ضعف نظام الري.",
    ),
    ("لا يستخدم الكتاب المقبل دليلًا على الوقائع", "لا يستخدم الكتاب دليلًا على الوقائع"),
)


def revise(rel, original):
    if rel != MARIB:
        return
    for before, after in PASSAGES:
        node, = original.main.find_all(string=lambda s: s and before in s)
        assert node.parent.name == "p" and node.count(before) == 1
        node.replace_with(node.replace(before, after))

    items = original.main.select(".references ol > li")
    assert len(items) == 12
    link, = items[9].find_all("a")
    assert link["href"] == OLD and link.string == OLD_LABEL
    link["href"] = PUBLISHER
    link.string = TITLE
    citation = BeautifulSoup("", "html.parser").new_tag("bdi", dir="ltr", lang="en")
    link.wrap(citation)
    link.insert_before(AUTHOR)
    link.insert_after(DETAILS)


def schema(rel, records):
    if rel == MARIB:
        article = records[URL + "#article"]
        assert article["dateModified"] == DATES[rel][:10]
        article["dateModified"] = STAMP
        citations = article["citation"]
        assert citations[9] == OLD and citations.count(OLD) == 1 and PUBLISHER not in citations
        citations[9] = PUBLISHER
    return records


def research_index(path, raw):
    if str(path) != "articles/research-index.json":
        return raw
    item, = [r for r in json.loads(raw)["items"] if r["url"] == URL]
    sources = item["primary_sources"]
    assert sources[5] == OLD and PUBLISHER not in sources
    assert raw.count(OLD.encode()) == 1
    return raw.replace(OLD.encode(), PUBLISHER.encode(), 1)
