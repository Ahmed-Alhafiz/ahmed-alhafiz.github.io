"""Replay R13-03 for the archived Arabic Nile article only."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T10:09:29Z"
NILE = "articles/nile-ancient-egypt-flood-calendar-state/index.html"
URL = "https://ahmedalhafiz.com/articles/nile-ancient-egypt-flood-calendar-state/"
DATES = {NILE: "2026-09-29T00:00:00+02:00"}
LETTER_I = "https://www.metmuseum.org/art/collection/search/545445"
LETTER_II = "https://www.metmuseum.org/art/collection/search/545446"
LETTER_III = "https://www.metmuseum.org/art/collection/search/545447"
ACCOUNT_VII = "https://www.metmuseum.org/art/collection/search/545451"

# The transcript on I discusses the collection. Separate letters [7] from account [8].
PASSAGES = (
    ("في رسالة من مصر القديمة", "في رسائل وحسابات من مصر القديمة"),
    ("والتفصيل الذي يعطي الوثيقة قوتها", "والتفصيل الذي يعطي هذه الأوراق قوتها"),
)
OLD = ("يذكر وصف إحدى الرسائل التفاوض على استئجار أرض\nوجباية ديون حبوب، "
       "ويعرض سجل آخر توزيع أكياس الغلال بين مواضع تخزين\nمختلفة مع حساب\nللكتان.")
LETTERS = "وتكشف رسائل حقانخت عن التفاوض على استئجار الأراضي وتحصيل ديون الحبوب،"
ACCOUNT = " بينما يسجل أحد حساباته كميات الغلال الموجودة في مواضع تخزين مختلفة، إلى جانب حساب للكتان."
NOTE = (
    '، تعليمات استئجار الأرض والشرح الصوتي لمجموعة الأوراق. '
    f'<a href="{LETTER_II}" target="_blank" rel="noopener noreferrer" lang="en" dir="ltr">Letter II</a>'
    '، خفض مخصّصات الأسرة من الشعير وتوزيعها واستئجار الأرض. '
    f'<a href="{LETTER_III}" target="_blank" rel="noopener noreferrer" lang="en" dir="ltr">Letter III</a>'
    '، طلب المساعدة في تحصيل دَين من الحبوب.'
)


def revise(rel, original):
    if rel != NILE:
        return
    for before, after in PASSAGES:
        node, = original.main.find_all(string=lambda s: s and before in s)
        assert node.parent.name == "p" and node.count(before) == 1
        node.replace_with(node.replace(before, after))

    node, = original.main.find_all(string=lambda s: s and OLD in s)
    assert node.parent.name == "p" and node.endswith(OLD)
    cite = node.next_sibling
    assert cite["href"] == "#source-7" and cite.next_sibling["href"] == "#source-8"
    node.replace_with(node.removesuffix(OLD) + LETTERS)
    cite.insert_after(ACCOUNT)

    item, = original.main.select("li#source-7")
    first, = item.find_all("a")
    assert first["href"] == LETTER_I and first.next_sibling == "، عقود الأرض وديون الحبوب."
    assert original.main.select_one("li#source-8 a")["href"] == ACCOUNT_VII
    first.next_sibling.replace_with(*list(BeautifulSoup(NOTE, "html.parser").contents))


def schema(rel, records):
    if rel == NILE:
        item = records[URL + "#article"]
        assert item["dateModified"] == DATES[rel][:10]
        item["dateModified"] = STAMP
        citations = item["citation"]
        assert citations[0] == LETTER_I and not {LETTER_II, LETTER_III}.intersection(citations)
        citations[1:1] = [LETTER_II, LETTER_III]
    return records
