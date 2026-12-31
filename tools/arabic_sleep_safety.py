"""V40. Replay only these three Arabic corrections on the archived originals."""
from bs4 import BeautifulSoup
from arabic_safety import URGENT, note, reference

STAMP = "2026-12-31T11:10:00Z"
PARALYSIS = "articles/sleep-paralysis-jathoom/index.html"
WALKING = "articles/sleepwalking-why-no-memory/index.html"
DECISION = "articles/possession-or-neurological-psychological-disorder/index.html"
DATES = {
    PARALYSIS: "2026-10-27T10:45:19+01:00",
    WALKING: "2026-12-25T17:09:12Z",
    DECISION: "2026-10-27T10:45:19+01:00",
}
STROKE = ("https://www.nhs.uk/conditions/stroke/symptoms/",
          "NHS، علامات السكتة الدماغية وطلب الإسعاف حتى لو زالت الأعراض")
REFERENCES = {
    PARALYSIS: {7: STROKE},
    WALKING: {
        11: ("https://www.fda.gov/consumers/consumer-updates/taking-z-drugs-insomnia-know-risks",
             "إدارة الغذاء والدواء الأمريكية (FDA)، ما العمل عند حدوث سلوك نوم معقّد بعد تناول أحد المنوّمات الثلاثة"),
    },
    DECISION: {
        9: ("https://www.nhs.uk/symptoms/what-to-do-if-someone-has-a-seizure-fit/",
            "NHS، متى تطلب الإسعاف عند حدوث نوبة وكيف تتّبع خطة الرعاية الفردية"),
        10: ("https://www.epilepsy.com/recognition/emergency-help",
             "مؤسسة الصرع، طلب الإسعاف عند بلوغ النوبة خمس دقائق"),
        11: ("https://www.resus.org.uk/professional-library/2025-resuscitation-guidelines/adult-basic-life-support-guidelines",
             "مجلس الإنعاش البريطاني، طلب الإسعاف فورًا عند غياب الاستجابة لدى البالغين"),
        12: STROKE,
        13: ("https://www.nhs.uk/symptoms/confusion/", "NHS، التشوش المفاجئ وضرورة المساعدة الفورية"),
        14: URGENT,
    },
}

# The warning and the decision step use exactly the same seizure threshold.
SEIZURE_CALL = (
    "<strong>اتصل بالإسعاف فورًا</strong> عند أول نوبة تشنجية، أو إذا بلغت النوبة خمس دقائق أو طالت أكثر من المعتاد، "
    "أو تكررت دون إفاقة كاملة، أو لم يستعد الشخص وعيه كاملًا بعدها."
)
WARNING = (
    SEIZURE_CALL
    + " <br>اتصل فورًا أيضًا عند صعوبة التنفس، أو فقدان الوعي مع غياب الاستجابة، أو إصابة خطيرة، "
    "أو محاولة إيذاء النفس أو الغير أو خطر مباشر على سلامة أحد."
    " <br>اطلب الإسعاف فورًا عند ظهور ضعف أو اضطراب في الكلام أو ارتباك بشكل مفاجئ. "
    "عند الاشتباه بسكتة، اطلب الإسعاف ولو زالت العلامات. لا تَقُد السيارة بنفسك."
    " <br><strong>اطلب تقييمًا طبيًا عاجلًا</strong> عند العجز الشديد عن العناية بالنفس دون خطر مباشر."
    " <br>للنوبات المألوفة اتّبع خطة الإسعاف الفردية إن كنت مدرّبًا عليها. قد لا يلزم الإسعاف إذا غابت علامات الخطر."
)
STEP = (
    SEIZURE_CALL + note(9) + note(10)
    + " <br>اطلب الإسعاف فورًا أيضًا إذا صَعُب التنفّس، أو حدثت إصابة خطيرة، أو فقد الشخص وعيه ولم يستجب." + note(11)
    + " <br>إذا ظهر فجأةً ارتباك أو ضعف في الوجه أو أحد الأطراف أو اضطراب في الكلام، فاتصل بالإسعاف فورًا. "
    "لا تنتظر زوال علامات السكتة، واطلب الإسعاف حتى لو اختفت. لا تَقُد السيارة بنفسك." + note(12) + note(13)
    + " <br>عند محاولة إيذاء النفس أو الغير أو وجود خطر مباشر على سلامة أحد، اتصل بالطوارئ فورًا. "
    "أمّا العجز الشديد عن العناية بالنفس دون خطر مباشر فيحتاج إلى <strong>تقييم طبي عاجل.</strong>" + note(14)
    + " <br>النوبة المألوفة من دون علامات خطر لا تستلزم الإسعاف في كل مرة. "
    "اتّبع خطة الإسعاف الفردية المتفق عليها مع الفريق المعالج إذا كنت مدرّبًا على تنفيذها." + note(9)
)

EDITS = {
    PARALYSIS: (
        ("العجز المفاجئ عن الحركة بعد الاستيقاظ الكامل، أو ضعف جهة واحدة، أو اضطراب الكلام والتنفس، أو فقدان الوعي والتشنج، لا يُفترض أنه «جاثوم» ويحتاج إلى تقييم عاجل بحسب الأعراض.",
         "يحدث الجاثوم عند الغفو أو الاستيقاظ، ويزول عادةً خلال ثوانٍ أو دقائق."
         " <br><strong>اتصل بالإسعاف فورًا</strong> إذا تدلّى جانب من الوجه فجأة، أو ظهر ضعف أو خدر مفاجئ في جهة من الجسم، أو اضطرب الكلام فجأة. "
         "قد تكون هذه علامات سكتة دماغية حتى عند الاستيقاظ. اطلب الإسعاف ولو اختفت الأعراض، ولا تَقُد السيارة بنفسك." + note(7)
         + " <br>واطلب الإسعاف فورًا عند شلل مفاجئ في اليقظة أو صعوبة شديدة في التنفس أو فقدان الوعي مع غياب الاستجابة أو تشنج مستمر. لا تنسب هذه الأعراض إلى الجاثوم."),
        ("لا توجد حركة سحرية تنهي كل نوبة،",
         "هذه الخطوات تخصّ شلل النوم المعتاد وحده. عند الاشتباه بسكتة، اتصل بالإسعاف فورًا. <br>لا توجد حركة سحرية تنهي كل نوبة،"),
        ("استشر طبيبًا أو عيادة نوم عندما:", "بعد استبعاد الطوارئ، استشر طبيبًا أو عيادة نوم عندما:"),
        ("اطلب رعاية عاجلة", "اتصل بالإسعاف فورًا"),
        (" إذا حدث ضعف أو شلل مفاجئ بعد اكتمال الاستيقاظ، ولا سيما إذا أصاب جهة واحدة أو ترافق مع تدلي الوجه أو صعوبة الكلام أو التنفس أو البلع؛ فهذه ليست الصورة المعتادة لشلل النوم.",
         " عند ضعف أو شلل مفاجئ في اليقظة، أو إذا صاحبت الشلل صعوبة في التنفس أو البلع. "
         "يكفي أن يتدلّى جانب من الوجه فجأة، أو تضعف ذراع، أو يضطرب الكلام للاشتباه بسكتة دماغية. "
         "لا تنتظر اجتماع العلامات أو زوالها. اطلب الإسعاف حتى لو اختفت، ولا تَقُد السيارة بنفسك." + note(7)),
        ("لتمييز شلل النوم عن الضعف أو الشلل المفاجئ الذي يستدعي رعاية عاجلة.",
         "لتمييز شلل النوم عن الضعف أو الشلل المفاجئ الذي يستدعي الإسعاف فورًا."),
        ("فقدان وعي مطوّل، تشنج مستمر، أو خطر مباشر على الشخص.",
         "فقدان وعي مع غياب الاستجابة، تشنج مستمر، أو خطر مباشر على الشخص. "
         "عند الاشتباه بسكتة دماغية، اطلب الإسعاف حتى لو زالت العلامات، ولا تَقُد السيارة بنفسك." + note(7)),
    ),
    WALKING: (
        ("تغيير دواء محتمل الصلة بالواقعة يناقش مع الطبيب.",
         "إذا اشتبهت في صلة دواء بما حدث، فناقش تغييره مع الطبيب، مع مراعاة استثناء المنوّمات الثلاثة المبيّن أدناه." + note(11)),
        ("لا توقف دواءً موصوفًا ولا تغيّر جرعته من نفسك بسبب واقعة ليلية؛ ناقش احتمال صلته بالنوبة مع الطبيب.",
         "<br><strong>تنبيه بشأن ثلاثة منوّمات.</strong> إذا تناولت زولبيديم (<bdi dir=\"ltr\">zolpidem</bdi>) "
         "أو زاليبلون (<bdi dir=\"ltr\">zaleplon</bdi>) أو إسزوبيكلون (<bdi dir=\"ltr\">eszopiclone</bdi>)، "
         "ثم حدث لك سلوك نوم معقّد كالمشي أو الطهو أو قيادة السيارة وأنت غير مستيقظ تمامًا، "
         "<strong>فأوقف تناول الدواء المعني فورًا واتصل بطبيبك في الحال.</strong> "
         "هذه توصية إدارة الغذاء والدواء الأمريكية (FDA)." + note(11)
         + " <br>لا تُعمّم هذه التوصية على أدوية أخرى. لا توقف دواءً آخر ولا تغيّر جرعته من تلقاء نفسك."),
    ),
    DECISION: (
        ("عند فقدان وعي جديد، تشنج مطوّل، ضعف مفاجئ، ارتباك حاد، محاولة إيذاء، خطر على النفس أو الآخرين، أو عجز شديد عن العناية بالنفس، اطلب تقييمًا طبيًا عاجلًا.",
         WARNING + " <br>"),
        (" هل هناك إصابة، فقد وعي، ضعف مفاجئ، تهديد، محاولة إيذاء أو ارتباك حاد؟",
         " " + STEP),
        ("لكن دراسات تاريخ الطب تبين أن مفردات التلبس والشيطان كانت ضمن الأطر التي فُهمت بها حالات نسمّي بعضَها اليوم اضطرابات نفسية أو عصبية، وأن الحدود بين الديني والطبي تغيّرت عبر القرون.",
         "تتبّع كِمب وويليامز في دراسة نُشرت عام ١٩٨٧ كيف فُسّرت بعض الاضطرابات النفسية بالتلبّس في أوروبا الغربية خلال العصور الوسطى وبدايات العصر الحديث. "
         "ولاحظا أن نطاق الاضطرابات المنسوبة إلى التلبّس ضاق تدريجيًا في المجمل، مع اختلافات بين الأفراد والثقافات في كل حقبة."),
        ("الصياغة الدقيقة ليست أن كل مريض في العصور الوسطى عُدَّ ممسوسًا، بل أن نطاق التفسير الروحي كان أوسع وأكثر تأثيرًا مما هو في الممارسة الطبية الحديثة.",
         "هذا الشاهد يخصّ تاريخ أوروبا الغربية، ولا يصحّ تعميمه على سائر المجتمعات."),
        ("Demonic possession and mental disorder: historical perspectives",
         "Kemp &amp; Williams (1987). Demonic possession and mental disorder in medieval and early modern Europe"),
    ),
}


def revise(rel, original):
    if rel not in EDITS:
        return
    for old, new in EDITS[rel]:
        node, = original.main.find_all(string=lambda s: s and old in s)
        assert node.count(old) == 1, rel
        left, _, right = node.partition(old)
        fragment = BeautifulSoup(new, "html.parser")
        node.replace_with(left, *list(fragment.contents), right)
    # The six original references on the sleep paralysis page have no IDs.
    sources = (original.main.select_one("ol.references") if rel == PARALYSIS
               else original.main.find(id="ref-1").parent)
    for n, (link, label) in REFERENCES[rel].items():
        assert sources.name == "ol" and len(sources.find_all("li", recursive=False)) == n - 1
        assert original.find(id=f"ref-{n}") is None
        sources.append(BeautifulSoup(reference(n, link, label), "html.parser").li)


def schema(rel, records):
    if rel in EDITS:
        url = "https://ahmedalhafiz.com/" + rel.removesuffix("index.html")
        item = records[url + "#article"]
        assert item["dateModified"] in (DATES[rel], DATES[rel][:10]), rel
        item["dateModified"] = STAMP
        if rel == PARALYSIS:
            item["citation"].append("https://www.nhs.uk/symptoms/paralysis/")
        for link, _ in REFERENCES[rel].values():
            assert link not in item["citation"]
            item["citation"].append(link)
    return records
