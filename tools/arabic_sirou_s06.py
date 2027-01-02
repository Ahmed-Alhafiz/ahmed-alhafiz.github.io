"""Replay the three approved S06 corrections on the pinned Arabic editions."""
from bs4 import BeautifulSoup

STAMP = "2027-01-02T15:14:31Z"
AI = "articles/teaching-names-ai-understanding/index.html"
WATER = "articles/water-civilization-power/index.html"
ANNEX = "articles/water-civilization-power/evidence/index.html"
DATES = {AI: "2026-10-15T00:00:00+02:00", WATER: "2026-09-27T00:00:00+02:00"}
PROBES = (
    "؛ لم تكن المجسات الخطية كافية، بينما تحسنت المجسات غير الخطية بصورة كبيرة.",
    ". وفي إعداد الدراسة الأصلية، كانت المجسات غير الخطية أنجح في استخراج حالة اللوحة من المجسات الخطية. "
    "وأظهر بحث لاحق إمكان استخراج تمثيل خطي عند ترميز القطع بحسب اللاعب الحالي وخصمه.",
)
TREATY = (
    "اتفاقية المياه التي تستضيفها لجنة الأمم المتحدة الاقتصادية لأوروبا تطلب الاستخدام المعقول والمنصف، واتفاقات محددة، وهيئات مشتركة بين الدول المتشاطئة.",
    "وتُلزم اتفاقية المياه الدول الأطراف المتشاطئة باستخدام المياه المشتركة بصورة معقولة ومنصفة، والتعاون من خلال اتفاقات أو ترتيبات مشتركة وهيئات مشتركة. "
    "أما التعاون مع الدول غير الأطراف فتشجعه الاتفاقية، دون أن تفرض بموجب مادتها التاسعة الالتزام الصريح نفسه بإبرام هذه الاتفاقات معها.",
)
NOTE = (
    "يوضح واجبات الاستخدام المعقول والمنصف، والاتفاقات المشتركة، والهيئات المشتركة، وتبادل البيانات.",
    "يوضح التزامات الدول الأطراف المتشاطئة في الاستخدام المعقول والمنصف والتعاون والاتفاقات والهيئات المشتركة وتبادل البيانات.",
)
REFERENCES = (
    (
        '<li id="ref-a10"><a href="https://arxiv.org/abs/2210.13382" rel="noopener noreferrer" target="_blank">Li et al., “Emergent World Representations,” 2022</a>. تجربة Othello-GPT: فك حالة اللوحة والتدخل في التمثيلات؛ دليل مهم لكنه في مجال لعبة مغلقة.</li>',
        '<li id="ref-a10"><bdi lang="en" dir="ltr">Li et al. (2023). '
        '<a href="https://arxiv.org/abs/2210.13382" rel="noopener noreferrer" target="_blank">Emergent World Representations: Exploring a Sequence Model Trained on a Synthetic Task</a>. '
        '<a href="https://openreview.net/forum?id=DeG07_TcZvT" rel="noopener noreferrer" target="_blank">ICLR 2023</a>.</bdi> '
        'تجربة Othello-GPT: فك حالة اللوحة والتدخل في التمثيلات؛ دليل مهم لكنه في مجال لعبة مغلقة. '
        '<bdi lang="en" dir="ltr">Nanda, Lee &amp; Wattenberg (2023). '
        '<a href="https://aclanthology.org/2023.blackboxnlp-1.2/" rel="noopener noreferrer" target="_blank">Emergent Linear Representations in World Models of Self-Supervised Sequence Models</a>. BlackboxNLP, 16–30. DOI 10.18653/v1/2023.blackboxnlp-1.2.</bdi> '
        'يبيّن البحث اللاحق أثر ترميز القطع بحسب اللاعب الحالي وخصمه في إمكان فك حالة اللوحة خطيًا.</li>',
    ),
    (
        '<li id="ref-a12"><a href="https://arxiv.org/abs/2303.03378" rel="noopener noreferrer" target="_blank">Driess et al., “PaLM-E,” 2023</a>. نموذج متعدد الوسائط وروبوتي يضيف الرؤية والحالة والفعل إلى اللغة؛ preprint.</li>',
        '<li id="ref-a12"><bdi lang="en" dir="ltr">Driess et al. (2023). '
        '<a href="https://proceedings.mlr.press/v202/driess23a.html" rel="noopener noreferrer" target="_blank">PaLM-E: An Embodied Multimodal Language Model</a>. Proceedings of the 40th International Conference on Machine Learning, PMLR 202, 8469–8488. (<a href="https://arxiv.org/abs/2303.03378" rel="noopener noreferrer" target="_blank">arXiv</a>)</bdi> '
        'نموذج متعدد الوسائط وروبوتي يضيف الرؤية والحالة والفعل إلى اللغة.</li>',
    ),
)


def revise(rel, original):
    edits = {AI: (PROBES,), WATER: (TREATY, NOTE), ANNEX: (NOTE,)}
    for old, new in edits.get(rel, ()):
        node, = original.main.find_all(string=lambda s: s and old in s)
        assert node.parent.name == "p" and node.count(old) == 1
        node.replace_with(node.replace(old, new))
    if rel == AI:
        for old, new in REFERENCES:
            before = BeautifulSoup(old, "html.parser").li
            entry, = original.main.find_all("li", id=before["id"])
            assert entry.get_text() == before.get_text() and entry.a["href"] == before.a["href"]
            entry.replace_with(BeautifulSoup(new, "html.parser").li)


def schema(rel, records):
    if rel in DATES:
        item = records["https://ahmedalhafiz.com/" + rel.removesuffix("index.html") + "#article"]
        assert item["dateModified"] == DATES[rel][:10]
        item["dateModified"] = STAMP
        if rel == AI:
            citations = item["citation"]
            for _, html in REFERENCES:
                urls = [a["href"] for a in BeautifulSoup(html, "html.parser").select("a[href]")]
                current, = [url for url in urls if url in citations]
                i = citations.index(current)
                citations[i:i + 1] = urls
    return records


# Preserve the existing BibTeX cite key and both download paths.
BIB = (
    """@misc{li2022othello,
  author = {Li, Kenneth and others},
  title = {Emergent World Representations: Exploring a Sequence Model Trained on a Synthetic Task},
  year = {2022},
  eprint = {2210.13382},
  archivePrefix = {arXiv}
}""",
    """@inproceedings{li2022othello,
  author = {Li, Kenneth and Hopkins, Aspen K. and Bau, David and Viégas, Fernanda and Pfister, Hanspeter and Wattenberg, Martin},
  title = {Emergent World Representations: Exploring a Sequence Model Trained on a Synthetic Task},
  booktitle = {The Eleventh International Conference on Learning Representations},
  year = {2023},
  url = {https://openreview.net/forum?id=DeG07_TcZvT},
  eprint = {2210.13382},
  archivePrefix = {arXiv}
}

@inproceedings{nanda-etal-2023-emergent,
  author = {Nanda, Neel and Lee, Andrew and Wattenberg, Martin},
  title = {Emergent Linear Representations in World Models of Self-Supervised Sequence Models},
  booktitle = {Proceedings of the 6th BlackboxNLP Workshop: Analyzing and Interpreting Neural Networks for NLP},
  publisher = {Association for Computational Linguistics},
  year = {2023},
  pages = {16--30},
  doi = {10.18653/v1/2023.blackboxnlp-1.2},
  url = {https://aclanthology.org/2023.blackboxnlp-1.2/}
}""",
)
RIS = (
    """TY  - RPRT
AU  - Li, Kenneth
TI  - Emergent World Representations: Exploring a Sequence Model Trained on a Synthetic Task
PY  - 2022
UR  - https://arxiv.org/abs/2210.13382
ER  -""",
    """TY  - CONF
AU  - Li, Kenneth
AU  - Hopkins, Aspen K.
AU  - Bau, David
AU  - Viégas, Fernanda
AU  - Pfister, Hanspeter
AU  - Wattenberg, Martin
TI  - Emergent World Representations: Exploring a Sequence Model Trained on a Synthetic Task
T2  - The Eleventh International Conference on Learning Representations
PY  - 2023
UR  - https://arxiv.org/abs/2210.13382
ER  -

TY  - CONF
AU  - Nanda, Neel
AU  - Lee, Andrew
AU  - Wattenberg, Martin
TI  - Emergent Linear Representations in World Models of Self-Supervised Sequence Models
T2  - Proceedings of the 6th BlackboxNLP Workshop: Analyzing and Interpreting Neural Networks for NLP
PB  - Association for Computational Linguistics
PY  - 2023
SP  - 16
EP  - 30
DO  - 10.18653/v1/2023.blackboxnlp-1.2
UR  - https://aclanthology.org/2023.blackboxnlp-1.2/
ER  -""",
)


def publication(path, raw):
    name = str(path)
    if name == WATER.removesuffix("index.html") + "evidence/claims.json":
        old, new = ('"note_ar": "' + s + '"' for s in NOTE)
    else:
        folder = AI.removesuffix("index.html")
        editions = {folder + sub + "references." + ext: pair
                    for sub in ("", "evidence/") for ext, pair in (("bib", BIB), ("ris", RIS))}
        if name not in editions:
            return raw
        old, new = editions[name]
    assert raw.count(old.encode()) == 1 and new.encode() not in raw
    return raw.replace(old.encode(), new.encode())
