"""Replay the three S02 tafsir corrections on the pinned Arabic editions."""

STAMP = "2027-01-01T23:10:39Z"
DAY = "articles/quran-day-thousand-fifty-thousand-years-relativity/index.html"
HEART = "articles/brain-consciousness-spirit-limits/index.html"
FIRE = "articles/iron-fire-light-matter-energy/index.html"
DATES = {
    DAY: "2026-09-28T00:00:00+02:00",
    HEART: "2026-10-03T00:00:00+02:00",
    FIRE: "2026-09-27T00:00:00+02:00",
}
EDITS = {
    # R07-03 https://quran.ksu.edu.sa/tafseer/tabary/sura22-aya47.html
    DAY: (
        "يبيّن الطبري أقوالًا في\n«اليوم»: نُقل أنه من أيام الخلق، وقيل من أيام الآخرة، وقيل في معنى\nالإمهال والثقل. ثم رجّح في سياق الآية نفي العجلة عن الله: ما يستبطئه\nالبشر لا يفوت الموعد الذي يقدّره الله، بدليل استمرار السياق إلى الإملاء\nللقرى الظالمة.",
        "نقل الطبري في «اليوم» قولًا بأنه من أيام الخلق، وآخر بأنه من أيام الآخرة. ثم ذكر أقوالًا في وجه الحديث عن طول اليوم بعد استعجال العذاب، منها أن اليوم يطول لثقله وما يُخاف فيه. ورجّح أن الله ينفي عن نفسه العجلة، فيُمهل إلى الأجل الذي قدّره. واستدلّ بما في الآية التالية من إمهال أهل القرى الظالمة. وبيّن في تأويله أن اليوم الواحد عند الله يومَ القيامة كألف سنة ممّا يعدّه الناس.",
    ),
    # R08-03 https://tafsir.app/qurtubi/22/46
    HEART: (
        "والقرطبي نقل كلام العرب في نسبة العقل إلى القلب وناقش المسألة ضمن لغة النص ومعهود الخطاب.",
        "أمّا القرطبي فعدّ القلب محلّ العقل، وذكر قولًا بأن محلّه الدماغ، وشكّ في صحّة نسبة هذا القول إلى أبي حنيفة. وينبغي أن نميّز بين هذا النقاش التفسيري القديم وما يدرسه علم الأعصاب اليوم من دور شبكات الدماغ في الإدراك والذاكرة.",
    ),
    # R14-07 https://quran.ksu.edu.sa/tafseer/tabary/sura56-aya73.html
    FIRE: (
        "، و«متاعًا» منفعة للمسافرين والمنتفعين.",
        ". وأمّا «متاعًا للمُقْوِين» فلمن تكون هذه المنفعة؟ نقل الطبري عن ابن عباس أن المُقْوِين هم المسافرون، وعن مجاهد أنهم كلّ من ينتفع بالنار، مسافرًا كان أو مقيمًا، وعن ابن زيد أنهم الجائعون. ورجّح الطبري أن المراد المسافر الذي لا زاد معه ولا شيء له.",
    ),
}


def revise(rel, original):
    if rel not in EDITS:
        return
    old, new = EDITS[rel]
    node, = original.main.find_all(string=lambda s: s and old in s)
    assert node.count(old) == 1 and new not in node, rel
    node.replace_with(node.replace(old, new))


def schema(rel, records):
    if rel in DATES:
        url = "https://ahmedalhafiz.com/" + rel.removesuffix("index.html")
        item = records[url + "#article"]
        assert item["dateModified"] == DATES[rel][:10], rel
        item["dateModified"] = STAMP
    return records
