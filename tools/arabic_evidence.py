"""Replay V43 on the two archived Arabic readings after V42.
The two later publications have separate prose digests in arabic-publications.json.
"""
from bs4 import BeautifulSoup
from arabic_safety import reference

STAMP = "2026-12-31T19:11:00Z"
TELEPATHY = "articles/telepathy-real-or-haram/index.html"
COFFEE = "articles/coffee-cup-reading-ruling/index.html"
QARIN = "articles/qarin-islam-thoughts-control/index.html"
DOUBT = "articles/religious-ocd-scrupulosity/index.html"
DATES = {
    TELEPATHY: "2026-12-27T13:38:09+01:00",
    COFFEE: "2026-12-27T13:20:45+01:00",
    QARIN: "2026-10-27T02:33:16+01:00",
    DOUBT: "2026-12-31T05:22:00Z",
}
# The short /3194/ displays a 404. Use the complete official permalink.
ORIGINAL = "https://binbaz.org.sa/fatwas/3194/الجن-المسلم-والجن-الكافر"
COMMENTARY = "https://islamweb.net/ar/fatwa/151225"
REF4 = ('<li id="ref-4"><strong>[٤] عبد العزيز بن باز.</strong> '
        f'<a href="{ORIGINAL}" target="_blank" rel="noopener noreferrer">الجن المسلم والجن الكافر</a>، في جوابه عن القرين. '
        f'وانظر <a href="{COMMENTARY}" target="_blank" rel="noopener noreferrer">فتوى إسلام ويب رقم ١٥١٢٢٥</a>، '
        '١٠ مارس ٢٠١١، في بيان الخلاف في المسألة.</li>')
REPORTS = (
    (10, "https://sunnah.com/muslim:361", "صحيح مسلم، ٣٦١، فيمن خُيّل إليه أنه أحدث في الصلاة"),
    (11, "https://sunnah.com/bukhari:137", "صحيح البخاري، ١٣٧، باب لا يتوضأ من الشك حتى يستيقن"),
)
EDITS = {
    QARIN: (
        "في مسألة ما في القلب، ينقل موقع «إسلام ويب» عن الشيخ ابن باز قولًا بأن للشيطان اطلاعًا، بتقدير الله، "
        "على ما يريده العبد وينويه من الخير والشر، ويصف الموقع المسألة بأنها محل بحث عند العلماء.",
        "أمّا ما في القلب، فيرى الشيخ عبد العزيز بن باز أن للشيطان، في حدود ما سمح الله له به، اطّلاعًا على ما يريده العبد "
        "وينويه من الخير والشر. وينقل موقع «إسلام ويب» هذا القول ويذكر أن المسألة محلّ بحث عند العلماء.",
    ),
    DOUBT: (
        "قد تكون الإجابة الدينية الموثوقة مهمة مرةً لتحديد القاعدة.",
        "قد تكون الإجابة الدينية الموثوقة مهمة مرةً لتحديد القاعدة. خذ مثلًا مَن دخل الصلاة على يقينٍ من طهارته ثم خُيّل إليه أنه أحدث. "
        "أرشده النبي ﷺ إلى ألّا ينصرف من صلاته لمجرّد الشكّ."
        ' <sup><a href="#ref-10" aria-label="المصدر 10">[١٠]</a></sup> '
        '<sup><a href="#ref-11" aria-label="المصدر 11">[١١]</a></sup> '
        "فلا يلزمه أن يراقب جسده أو يفتّش عن علامة. هذا حكم الشكّ في انتقاض الوضوء في هذه الحال، ولا يُغني عن علاج الوسواس. <br>",
    ),
}


def revise(rel, original):
    if rel not in EDITS:
        return
    old, new = EDITS[rel]
    node, = original.main.find_all(string=lambda s: s and old in s)
    assert node.count(old) == 1, rel
    left, _, right = node.partition(old)
    node.replace_with(left, *list(BeautifulSoup(new, "html.parser").contents), right)
    if rel == QARIN:
        item, = original.main.select("li#ref-4")
        assert item.a["href"] == COMMENTARY and "مصدر ناقل لقول ابن باز" in item.get_text()
        item.replace_with(BeautifulSoup(REF4, "html.parser").li)
    else:
        sources, = original.main.select("ol.references")
        for number, link, label in REPORTS:
            assert len(sources.find_all("li", recursive=False)) == number - 1
            assert original.find(id=f"ref-{number}") is None
            sources.append(BeautifulSoup(reference(number, link, label), "html.parser").li)


def schema(rel, records):
    if rel in EDITS:
        url = "https://ahmedalhafiz.com/" + rel.removesuffix("index.html")
        item = records[url + "#article"]
        assert item["dateModified"] in (DATES[rel], DATES[rel][:10]), rel
        item["dateModified"] = STAMP
        citations = item["citation"]
        if rel == QARIN:
            assert citations.count(COMMENTARY) == 1 and ORIGINAL not in citations
            citations.insert(citations.index(COMMENTARY), ORIGINAL)
        else:
            for _, link, _ in REPORTS:
                assert link not in citations
                citations.append(link)
    return records
