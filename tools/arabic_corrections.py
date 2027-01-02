"""V38 through V43, S01–S07 and reference notes. Reproduce the dated Arabic corrections on pinned editions.

The later first-aid article is already pinned in arabic-publications.json.
Apply the archived corrections in order, preserving each batch separately.
"""
import json
import re
from datetime import datetime

import arabic_care_safety
import arabic_evidence
import arabic_reference_notes
import arabic_reference_safety
import arabic_safety
import arabic_sirou_s01
import arabic_sirou_s02
import arabic_sirou_s03a
import arabic_sirou_s03b
import arabic_sirou_s04a
import arabic_sirou_s04b
import arabic_sirou_s05
import arabic_sirou_s06
import arabic_sirou_s07
import arabic_sleep_safety

ORIGIN = "https://ahmedalhafiz.com/"
STAMP = "2026-12-31T00:38:00Z"
AGE = "articles/age-of-universe-13-8-billion-years/index.html"
GAME = "articles/turing-test-ai-consciousness/index.html"
FAMILY = "articles/umm-abbas-family-fear/index.html"
PANIC = "articles/panic-attack-or-heart-attack/index.html"
DATES = {
    AGE: "2026-10-15T00:00:00+02:00",
    GAME: "2026-10-15T00:00:00+02:00",
    FAMILY: "2026-12-25T16:59:37Z",
    PANIC: "2026-12-27T18:42:11+01:00",
}
# Planck VI, tables 1 and 2. Computing Machinery and Intelligence, section 1.
# The two family references became paraphrases in the withdrawal edition.
EDITS = {
    AGE: (
        ("يقيس ثابت هابل معدل التمدد الحالي بوحدات سرعة لكل وحدة مسافة. ومقلوبه يعطي مقياسًا زمنيًا تقريبيًا يسمى أحيانًا «زمن هابل». لو كان المعدل ثابتًا طوال التاريخ لكان هذا التقريب قريبًا من العمر مباشرة.",
         "لكن كم سنة نرجع؟ إذا أخذنا قيمة ثابت هابل اليوم من نتائج بلانك، نحو 67.4 كيلومترًا في الثانية لكل ميغابارسك، فإن مقلوبها يعطينا نحو 14.5 مليار سنة. هذا «زمن هابل». فلماذا نقول إن عمر الكون نحو 13.8 مليار سنة؟"),
        ("لكنه لم يكن ثابتًا.",
         "تخيّل رسمًا يبيّن كيف يتغيّر عامل القياس الكوني مع الزمن. ضع مسطرة عند نقطة اليوم على المنحنى بحيث تتبع ميله، ثم ارسم خطًّا مستقيمًا إلى الوراء. يقطع الخطّ محور الزمن عند نقطة تسبق اليوم بنحو 14.5 مليار سنة. افترضنا هنا أن عامل القياس يزداد بالمقدار نفسه كل سنة. أمّا لو ثبت معامل هابل نفسه لازداد عامل القياس بالنسبة نفسها كل سنة، وهذا نموّ أُسّي. لحساب العمر نتتبّع المنحنى نفسه."),
    ),
    GAME: (
        ("لذلك استبدل السؤال بلعبة محاكاة: يتبادل محقق رسائل مكتوبة مع طرفين مخفيين، أحدهما إنسان والآخر آلة، ويحاول معرفة أيهما الإنسان.",
         "بدأ تورنغ «لعبة المحاكاة» بثلاثة أشخاص. يسأل المحقّق رجلًا وامرأةً لا يراهما، ويحاول أن يعرف من الإجابات المكتوبة أيّهما الرجل وأيّهما المرأة. يسعى الرجل إلى تضليله، وتسعى المرأة إلى مساعدته. ثم سأل تورنغ عمّا إذا كان المحقّق سيُخطئ بالقدر نفسه لو حلّت آلة محلّ الرجل. وفي الصيغة الشائعة اليوم يحاول المحقّق أن يميّز بين إنسان وآلة."),
    ),
    FAMILY: (
        ("الاقتباسان من ص١٩٤ وص٢٠٠.", "نُقل موقف الشيخ بالمعنى عن ص١٩٤ وص٢٠٠."),
    ),
}


def corrected_text(rel, original):
    for old, new in EDITS.get(rel, ()):
        node, = original.main.find_all(string=lambda s: s and old in s)
        assert node.count(old) == 1 and new not in node, rel
        node.replace_with(node.replace(old, new))
    arabic_safety.revise(rel, original)
    arabic_sleep_safety.revise(rel, original)
    arabic_care_safety.revise(rel, original)
    arabic_reference_safety.revise(rel, original)
    arabic_evidence.revise(rel, original)
    arabic_sirou_s01.revise(rel, original)
    arabic_sirou_s02.revise(rel, original)
    arabic_reference_notes.revise(rel, original)
    arabic_sirou_s03a.revise(rel, original)
    arabic_sirou_s03b.revise(rel, original)
    arabic_sirou_s04a.revise(rel, original)
    arabic_sirou_s04b.revise(rel, original)
    arabic_sirou_s05.revise(rel, original)
    arabic_sirou_s06.revise(rel, original)
    arabic_sirou_s07.revise(rel, original)


def corrected_schema(rel, records):
    if rel in EDITS:
        url = ORIGIN + rel.removesuffix("index.html")
        item = records[url + "#article"]
        assert item["dateModified"] in (DATES[rel], DATES[rel][:10]), rel
        item["dateModified"] = STAMP
    records = arabic_safety.schema(rel, records)
    records = arabic_sleep_safety.schema(rel, records)
    records = arabic_care_safety.schema(rel, records)
    records = arabic_reference_safety.schema(rel, records)
    records = arabic_evidence.schema(rel, records)
    records = arabic_sirou_s01.schema(rel, records)
    records = arabic_sirou_s02.schema(rel, records)
    records = arabic_reference_notes.schema(rel, records)
    records = arabic_sirou_s03a.schema(rel, records)
    records = arabic_sirou_s03b.schema(rel, records)
    records = arabic_sirou_s04a.schema(rel, records)
    records = arabic_sirou_s04b.schema(rel, records)
    records = arabic_sirou_s05.schema(rel, records)
    records = arabic_sirou_s06.schema(rel, records)
    return arabic_sirou_s07.schema(rel, records)


def corrected_feed(path, raw):
    """Apply V38 through V43, S01–S07 and reference notes to the historical feed, never to the candidate."""
    raw = update_batch(path, raw, DATES, STAMP)
    raw = update_batch(path, raw, arabic_safety.DATES, arabic_safety.STAMP)
    raw = update_batch(path, raw, arabic_sleep_safety.DATES, arabic_sleep_safety.STAMP)
    raw = update_batch(path, raw, arabic_care_safety.DATES, arabic_care_safety.STAMP)
    raw = update_batch(path, raw, arabic_reference_safety.DATES, arabic_reference_safety.STAMP)
    raw = update_batch(path, raw, arabic_evidence.DATES, arabic_evidence.STAMP)
    raw = update_batch(path, raw, arabic_sirou_s01.DATES, arabic_sirou_s01.STAMP)
    raw = update_batch(path, raw, arabic_sirou_s02.DATES, arabic_sirou_s02.STAMP)
    raw = update_batch(path, raw, arabic_reference_notes.DATES, arabic_reference_notes.STAMP)
    raw = update_batch(path, raw, arabic_sirou_s03a.DATES, arabic_sirou_s03a.STAMP)
    raw = update_batch(path, raw, arabic_sirou_s03b.DATES, arabic_sirou_s03b.STAMP)
    raw = arabic_sirou_s04a.research_index(path, raw)
    raw = update_batch(path, raw, arabic_sirou_s04a.DATES, arabic_sirou_s04a.STAMP)
    raw = update_batch(path, raw, arabic_sirou_s04b.DATES, arabic_sirou_s04b.STAMP)
    raw = update_batch(path, raw, arabic_sirou_s05.DATES, arabic_sirou_s05.STAMP)
    raw = arabic_sirou_s06.publication(path, raw)
    raw = update_batch(path, raw, arabic_sirou_s06.DATES, arabic_sirou_s06.STAMP)
    return update_batch(path, raw, arabic_sirou_s07.DATES, arabic_sirou_s07.STAMP)


def update_batch(path, raw, changes, stamp):
    name = str(path)
    if name not in ("articles/feed.xml", "articles/feed.json"):
        return raw
    dates = {ORIGIN + p.removesuffix("index.html"): t for p, t in changes.items()}
    text = raw.decode("utf-8")
    if name.endswith(".json"):
        feed = json.loads(text)
        for url, old in dates.items():
            row, = [r for r in feed["items"] if r["url"] == url]
            assert row["date_modified"] == old, url
            row["date_modified"] = stamp
        return (json.dumps(feed, indent=2, ensure_ascii=False) + "\n").encode()
    header, sep, body = text.partition("<entry>")
    for url, old in dates.items():
        marker = "<id>" + url + "</id>"
        assert body.count(marker) == 1
        left, _, tail = body.partition(marker)
        entry, end, rest = tail.partition("</entry>")
        prev = f"<updated>{old}</updated>"
        assert end and entry.count(prev) == 1, url
        body = left + marker + entry.replace(prev, f"<updated>{stamp}</updated>") + end + rest
    latest = max(re.findall(r"<updated>([^<]+)</updated>", body), key=datetime.fromisoformat)
    assert header.count("<updated>") == 1
    header = re.sub(r"<updated>[^<]+</updated>", f"<updated>{latest}</updated>", header)
    return (header + sep + body).encode()
