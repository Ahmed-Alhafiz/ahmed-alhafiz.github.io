"""Replay V42 on the three archived Arabic readings. The later panic article
has its own signed-off prose digest in arabic-publications.json.
"""
from bs4 import BeautifulSoup
from arabic_safety import URGENT, reference

STAMP = "2026-12-31T15:18:00Z"
PANIC = "articles/panic-attack-or-heart-attack/index.html"
PHOTO = "articles/magic-with-personal-photo/index.html"
CAMPUS = "articles/cyberbullying-university-rumor-stigma/index.html"
CARE = "articles/spiritual-healing-exploitation-safeguarding/index.html"
DATES = {
    PANIC: "2026-12-31T00:38:00Z",
    PHOTO: "2026-10-27T10:45:19+01:00",
    CAMPUS: "2026-12-25T16:59:37Z",
    CARE: "2026-12-31T12:14:00Z",
}
EVIDENCE = ("https://www.esafety.gov.au/report/how-to-collect-evidence",
            "توثيق الإساءة من دون نسخ صور القاصرين الحميمة أو تداولها")
ADD = {PHOTO: (11, EVIDENCE), CAMPUS: (9, URGENT)}

# Published author line, Journal of Cognition and Culture 10 (2010), p. 391.
# Keep the original abstract's scope and the article's distinction between
# physiological responses and proposed explanations for those responses.
EDITS = {
    PHOTO: (
        ("وفي بحث لبروس هود وكاثرين دونيلي سنة٢٠١٠،",
         "وفي بحث لبروس هود وكاثرين دونيلي وأوته ليوناردس وبول بلوم سنة ٢٠١٠،"),
        ("[٦] Bruce M. Hood & Katherine Donnelly،٢٠١٠.",
         '[٦] <bdi dir="ltr" lang="en">Bruce M. Hood, Katherine Donnelly, Ute Leonards &amp; Paul Bloom</bdi>، ٢٠١٠.'),
        ("احتفظ بالرسالة واسم الحساب ورابطه وتوقيت التواصل قبل الحظر والإبلاغ، دون إعادة تداول الصور الخاصة.",
         "دوّن نصّ التهديد وأسماء الحسابات وروابطها ورابط المنشور إن وُجد وتاريخ التواصل ووقته. لا تُعِد تداول الصور الخاصة. "
         "<br><strong>إذا وجدتَ صورة أو مقطعًا فيه عُري أو محتوى جنسي لشخص دون الثامنة عشرة،</strong> "
         "فلا تُنزّل الملف ولا تحفظه ولا تنسخه ولا تلتقط له صورة شاشة ولا تُعِد إرساله، حتى بغرض التوثيق. "
         "أبلغ جهة حماية الطفل المختصة في بلدك والمنصّة بالبيانات التي دوّنتها من دون إرفاق المادة."
         ' <sup><a href="#ref-11" aria-label="المصدر 11">[١١]</a></sup> <br>'),
        ("وحفظ الأدلة ووقف التواصل وطلب الدعم.",
         "وتوثيق التهديد على النحو السابق ووقف التواصل وطلب الدعم."),
    ),
    CAMPUS: (
        ("احفظ الرسائل وتوقيتها وما يثبت إعادة النشر",
         "إذا كان العنف وشيكًا، أو كان هناك خطر مباشر على حياتك أو حياة غيرك، أو لم تستطع الحفاظ على سلامتك أو سلامة غيرك، "
         "<strong>فاتصل بالطوارئ المحلية فورًا.</strong> لا تنتظر جمع الأدلة. "
         "وإذا كنت في ضائقة شديدة أو راودتك أفكار انتحارية من دون خطر مباشر وكنت قادرًا على البقاء آمنًا، "
         'فاطلب <a href="#ref-9">تقييمًا عاجلًا للصحة النفسية</a>. '
         "<br>حين تصبح في أمان، احفظ الرسائل وتوقيتها وما يثبت إعادة النشر"),
        (" إذا رافق الأمر تهديد مباشر أو خطر على سلامتك، اطلب مساعدة عاجلة محلية.", ""),
    ),
    CARE: (
        ("وتشير دراسات التعاون مع المداوين التقليديين إلى أهمية الإحالة والتواصل مع الخدمات النفسية بدل بناء جدار بين المجتمع والرعاية، مع الانتباه إلى تفاوت التدريب والممارسات.",
         "وفي مراجعة استكشافية نشرها جيلكا وزملاؤه عام ٢٠٢٥، عرض الباحثون أمثلة على تعاون المداوين التقليديين مع الفرق الطبية "
         "وإحالة المرضى إلى خدمات الصحة النفسية وفق إجراءات محدّدة. والأدلة محدودة. "
         "<br>في تجربتين عشوائيتين، تحسّنت الأعراض النفسية بدرجة أكبر حين أُضيفت الرعاية الطبية إلى المداواة التقليدية، "
         "مقارنةً بالمداواة التقليدية وحدها. لم تقارن التجربتان الرعاية المشتركة بالرعاية الطبية وحدها، "
         "فلا تثبتان تفوّق الأولى على الثانية، ولا تثبتان فاعلية المداواة التقليدية بمفردها."),
    ),
}

# Jilka et al., discussion and limitations. The corrigendum (gmh.2025.32)
# corrects an affiliation only. The old PMID describes pelvic MRI.
OLD = "https://pubmed.ncbi.nlm.nih.gov/35836610/"
NEW = "https://pubmed.ncbi.nlm.nih.gov/40160384/"
OLD_LABEL = ("Collaboration and referral between traditional/faith healers and mental-health professionals: systematic review, 2022"
             ". مراجعة للعوائق والممكنات في الإحالة والتعاون.")
CARE_REF = ('<li id="ref-8"><bdi dir="ltr" lang="en">Jilka S et al. '
            f'<a href="{NEW}" target="_blank" rel="noopener noreferrer">'
            'A scoping review to evaluate the efficacy of combining traditional healing and modern psychiatry in global mental healthcare</a>. '
            'Cambridge Prisms: Global Mental Health. 2025, 12, e35. DOI 10.1017/gmh.2025.20</bdi></li>')


def extra_reference(rel):
    n, (link, label) = ADD[rel]
    if rel == PHOTO:
        return ('<li id="ref-11"><strong>[١١] هيئة السلامة الإلكترونية الأسترالية.</strong> '
                f'<a href="{link}" target="_blank" rel="noopener noreferrer">{label}</a>.</li>')
    return reference(n, link, label)


def revise(rel, original):
    if rel not in EDITS:
        return
    for old, new in EDITS[rel]:
        node, = original.main.find_all(string=lambda s: s and old in s)
        assert node.count(old) == 1, rel
        left, _, right = node.partition(old)
        fragment = BeautifulSoup(new, "html.parser")
        node.replace_with(left, *list(fragment.contents), right)
    if rel in ADD:
        n, _ = ADD[rel]
        sources, = [ol for ol in original.main.find_all("ol") if ol.select_one('a[href^="https://"]')]
        assert len(sources.find_all("li", recursive=False)) == n - 1
        assert original.find(id=f"ref-{n}") is None
        sources.append(BeautifulSoup(extra_reference(rel), "html.parser").li)
    if rel == CARE:
        item, = original.main.select("li#ref-8")
        assert item.a["href"] == OLD and item.get_text().strip() == OLD_LABEL
        item.replace_with(BeautifulSoup(CARE_REF, "html.parser").li)


def schema(rel, records):
    if rel in EDITS:
        url = "https://ahmedalhafiz.com/" + rel.removesuffix("index.html")
        item = records[url + "#article"]
        assert item["dateModified"] in (DATES[rel], DATES[rel][:10]), rel
        item["dateModified"] = STAMP
        citations = item["citation"]
        if rel == CARE:
            assert citations[7] == OLD and citations.count(OLD) == 1 and NEW not in citations
            citations[7] = NEW
        else:
            link = ADD[rel][1][0]
            assert link not in citations
            citations.append(link)
    return records
