"""Replay R14-03 through R14-06 on the archived Arabic river article only."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T05:10:19Z"
RIVER = "articles/river-civilizations-water-state/index.html"
DATES = {RIVER: "2026-10-15T00:00:00+02:00"}

# Singh et al., p. 12 (10.1038/s41467-017-01643-9), and Solanki et al., pp. 1, 5–7.
PASSAGES = (
    (
        "لكن دراسة جيومورفولوجية منشورة في Nature Communications وجدت أن مستوطنات حضارة السند في مناطق من شمال غرب الهند ارتبطت بوادي نهر قديم متروك، وأن مواقع كبيرة مثل راخيغارهي لم تكن ملاصقة لقناة هيمالاية ضخمة نشطة وقت ازدهارها. ربما وفر الوادي القديم تضاريس مناسبة ومياهًا موسمية أو جوفية من دون خطر نهر جبلي هائج.",
        "لكن دراسة جيومورفولوجية نُشرت عام 2017 في Nature Communications وجدت أن مستوطنات عديدة من حضارة السند في شمال غرب الهند نشأت على امتداد وادٍ غادره نهر ستلج قبل ذلك بآلاف السنين. ظلّ الوادي يجمع مياه الأمطار الموسمية، ولعلّ استقراره النسبي ساعد الناس على الإقامة فيه. أما راخيغارهي فتبعد عن المجرى المدروس 50 كيلومترًا على الأقل. وتبقى صلتها بمجرى آخر هو دريشادفاتي فرضية تحتاج إلى أدلة ميدانية تُثبت جريان الماء فيه وتحدّد زمنه.",
    ),
    (
        "وتشير دراسة حديثة عن تحول المجتمعات الهارابية إلى تداخل فترات جفاف ممتدة مع فيضانات وتحولات نهرية وتغيرات اجتماعية.",
        "وفي دراسة نُشرت عام 2025، قارن سولانكي وزملاؤه سجلات المناخ القديم بنتائج المحاكاة. ورجّحوا أن حوض السند شهد فترات جفاف طويلة تزامن فيها نقص الأمطار مع تراجع تدفّق الأنهار. وربما أسهم شحّ الماء في انتقال بعض السكان من مراكز هارابية كبرى.",
    ),
)

# Keep the three original anchors, including their attributes and destinations.
# Each entry pins the list position, old label, and complete replacement citation.
SOURCES = (
    (
        4, "https://wires.onlinelibrary.wiley.com/doi/10.1002/wat2.1230",
        "Altaweel et al. (2019), Water management in Mesopotamia from the sixth till the first millennium B.C.",
        "Stephanie Rost (2017). ",
        "Water management in Mesopotamia from the sixth till the first millennium B.C.",
        " WIREs Water, 4(5), e1230. DOI: 10.1002/wat2.1230.",
    ),
    (
        5, "https://refubium.fu-berlin.de/handle/fub188/23835",
        "Rost (2017), Irrigation in 3rd Millennium Southern Mesopotamia",
        "Ingo Schrakamp (2018). ",
        "Irrigation in 3rd Millennium Southern Mesopotamia: Cuneiform Evidence from the Early Dynastic IIIb City-State of Lagash (2475–2315 BC)",
        ". In J. Berking (Ed.), Water Management in Ancient Civilizations (pp. 117–195). Edition Topoi. DOI: 10.17171/3-53-7.",
    ),
    (
        10, "https://www.nature.com/articles/s43247-025-02901-1",
        "Giosan et al. (2025), River drought forcing of the Harappan metamorphosis",
        "Hiren Solanki, Vikrant Jain, Kaustubh Thirumalai, Balaji Rajagopalan & Vimal Mishra (2025). ",
        "River drought forcing of the Harappan metamorphosis",
        ". Communications Earth & Environment, 6, 926. Published 27 November 2025. DOI: 10.1038/s43247-025-02901-1.",
    ),
)


def revise(rel, original):
    if rel != RIVER:
        return
    for before, after in PASSAGES:
        node, = original.main.find_all(string=lambda s: s and before in s)
        assert node.parent.name == "p" and node.count(before) == 1
        node.replace_with(node.replace(before, after))

    items = original.main.select("ol.references > li")
    assert len(items) == 10
    for number, url, label, authors, title, details in SOURCES:
        item = items[number - 1]
        link, = item.find_all("a")
        assert link["href"] == url and link.string == label
        assert item.get_text() == label + "."
        citation = BeautifulSoup("", "html.parser").new_tag("bdi", dir="ltr", lang="en")
        citation.append(authors)
        link.string = title
        citation.append(link.extract())
        citation.append(details)
        item.clear()
        item.append(citation)


def schema(rel, records):
    if rel == RIVER:
        article = records["https://ahmedalhafiz.com/" + RIVER.removesuffix("index.html") + "#article"]
        assert article["dateModified"] == DATES[rel][:10]
        article["dateModified"] = STAMP
    return records
