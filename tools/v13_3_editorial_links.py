#!/usr/bin/env python3
"""Verify the reviewed V13.3 related-reading additions, without editing pages."""
import argparse, json
from pathlib import Path
from bs4 import BeautifulSoup
from v13_1_editorial_link_review import collect,locale,ROOT

# Curated same-language source -> target pairs. Reciprocal recommendations
# were preferred. Clinical topics retain evidence boundaries; cross-book
# group-behavior links compare mechanisms, not religious groups or diagnoses.
PAIRS = json.loads(r'''[["/articles/who-are-the-kharijites/","/articles/abdullah-ibn-saba/"],["/articles/teaching-names-ai-understanding/","/articles/adam-all-languages-origin-language/"],["/articles/memory-gaps-unremembered-actions/","/articles/depersonalization-derealization-feeling-unreal/"],["/articles/human-embryo-quran-stages/","/articles/dna-code-genetic-information/"],["/articles/iron-fire-light-matter-energy/","/articles/green-tree-fire-photosynthesis/"],["/articles/shams-al-maarif-truth-reading-ruling/","/articles/hexagram-magic-seal-of-solomon-umm-abbas/"],["/articles/adam-all-languages-origin-language/","/articles/how-concepts-form-adam-names-scientific-models/"],["/articles/civilization-knowledge-justice-collapse/","/articles/injustice-fall-of-states-quran-history/"],["/articles/difference-between-ruya-and-dreams/","/articles/jinn-dream-fear-meaning/"],["/articles/major-signs-of-the-hour-in-order/","/articles/minor-signs-of-the-hour-in-order/"],["/articles/magic-with-personal-photo/","/articles/shams-al-maarif-truth-reading-ruling/"],["/articles/takfir-in-islam/","/articles/wala-bara-in-islam/"],["/de/articles/teaching-names-ai-understanding/","/de/articles/adam-all-languages-origin-language/"],["/de/articles/ratq-fatq-big-bang/","/de/articles/before-big-bang-science-limits/"],["/de/articles/memory-gaps-unremembered-actions/","/de/articles/depersonalization-derealization-feeling-unreal/"],["/de/articles/human-embryo-quran-stages/","/de/articles/dna-code-genetic-information/"],["/de/articles/iron-fire-light-matter-energy/","/de/articles/green-tree-fire-photosynthesis/"],["/de/articles/shams-al-maarif-truth-reading-ruling/","/de/articles/hexagram-magic-seal-of-solomon-umm-abbas/"],["/de/articles/adam-all-languages-origin-language/","/de/articles/how-concepts-form-adam-names-scientific-models/"],["/de/articles/water-civilization-power/","/de/articles/injustice-fall-of-states-quran-history/"],["/de/articles/jinn-existence-quran-sunnah/","/de/articles/jinn-dream-fear-meaning/"],["/de/articles/universe-expansion-wa-inna-lamusiun/","/de/articles/quran-day-thousand-fifty-thousand-years-relativity/"],["/de/articles/magic-with-personal-photo/","/de/articles/shams-al-maarif-truth-reading-ruling/"],["/de/articles/ai-soul-consciousness-understanding-taklif/","/de/articles/turing-test-ai-consciousness/"],["/de/articles/cyberbullying-university-rumor-stigma/","/de/articles/wie-gewissheit-zu-gewalt-wird/"],["/en/articles/teaching-names-ai-understanding/","/en/articles/adam-all-languages-origin-language/"],["/en/articles/memory-gaps-unremembered-actions/","/en/articles/depersonalization-derealization-feeling-unreal/"],["/en/articles/iron-fire-light-matter-energy/","/en/articles/green-tree-fire-photosynthesis/"],["/en/articles/shams-al-maarif-truth-reading-ruling/","/en/articles/hexagram-magic-seal-of-solomon-umm-abbas/"],["/en/articles/cyberbullying-university-rumor-stigma/","/en/articles/how-certainty-becomes-violence/"],["/en/articles/quran-science-method-evidence/","/en/articles/how-concepts-form-adam-names-scientific-models/"],["/en/articles/jinn-existence-quran-sunnah/","/en/articles/jinn-dream-fear-meaning/"],["/en/articles/spiritual-healing-exploitation-safeguarding/","/en/articles/love-magic-reconciliation-ruling/"],["/en/articles/unwanted-intrusive-thoughts-meaning/","/en/articles/qarin-islam-thoughts-control/"],["/en/articles/spiritual-healing-exploitation-safeguarding/","/en/articles/shams-al-maarif-truth-reading-ruling/"],["/en/articles/magic-with-personal-photo/","/en/articles/sprinkled-magic-water-door-evidence/"],["/en/articles/umm-abbas-family-fear/","/en/guides/arabic-psychological-horror/"],["/id/articles/besi-api-cahaya-al-quran/","/id/articles/api-pohon-hijau-yasin-80/"],["/id/articles/bahasa-nabi-adam/","/id/articles/bagaimana-konsep-terbentuk/"],["/id/articles/ai-dan-nama-nama-adam/","/id/articles/bahasa-nabi-adam/"],["/id/articles/kitab-syamsul-maarif-hukum-membaca/","/id/articles/bintang-segi-enam-cincin-sulaiman/"],["/id/articles/hilang-ingatan-sesaat/","/id/articles/depersonalisasi-derealisasi/"],["/id/articles/cyberbullying-di-kampus/","/id/articles/keyakinan-kelompok-dan-kekerasan/"],["/id/articles/mengapa-peradaban-runtuh/","/id/articles/kezaliman-dan-keruntuhan-negara/"],["/id/articles/sihir-lewat-foto/","/id/articles/kitab-syamsul-maarif-hukum-membaca/"],["/id/articles/tahapan-janin-dalam-al-quran/","/id/articles/kode-genetik-dna/"],["/id/articles/apakah-jin-ada-dalil/","/id/articles/mimpi-melihat-jin-pertanda-sihir/"],["/id/articles/satu-hari-seribu-lima-puluh-ribu-tahun/","/id/articles/penciptaan-langit-bumi-enam-hari/"],["/id/articles/usia-alam-semesta-13-8-miliar-tahun/","/id/articles/sebelum-big-bang/"],["/id/articles/novel-umm-abbas/","/id/guides/horor-psikologis-novel-arab/"]]''')
HEADINGS={'ar':'مقالات ذات صلة','en':'Related articles','de':'Ähnliche Artikel','id':'Artikel terkait'}
LABELS=('أمّ عبّاس','قُلْ سيروا في الأرض','كتاب الكتب','جُهيمان')

def related_section(main,lang):
    sections=[s for s in main.select('section') if (h:=s.select_one(':scope > .sect > h2')) and h.get_text(strip=True)==HEADINGS[lang]]
    assert len(sections)==1,(lang,'related section count',len(sections))
    return sections[0]

def work_index():
    first=(ROOT/'a/main.js').read_text(encoding='utf-8').splitlines()[0]
    return json.loads(first.split('worksIndex=',1)[1].rstrip(';'))

def verify(base):
    old_paths,old,_=collect(base)
    paths,new,_=collect()
    assert paths==old_paths and len(paths)==264
    wanted={tuple(x) for x in PAIRS}
    low={t for t in old_paths if len(old[t])<=1}
    assert len(wanted)==len(PAIRS)==50 and {t for s,t in wanted}==low
    added={(s,t) for t in paths for s in new[t]-old[t]}
    removed={(s,t) for t in paths for s in old[t]-new[t]}
    assert added==wanted and not removed,(len(added),len(removed),sorted(wanted-added))
    assert all(len(new[t])>=2 for t in paths)
    index=work_index()
    for source,target in PAIRS:
        lang=locale(source);assert lang==locale(target)
        s=BeautifulSoup((ROOT/source.lstrip('/')/'index.html').read_text(encoding='utf-8'),'html.parser')
        t=BeautifulSoup((ROOT/target.lstrip('/')/'index.html').read_text(encoding='utf-8'),'html.parser')
        section=related_section(s.main,lang)
        cards=section.select('a.entry[href]')
        matches=section.select(f'a.entry[href="{target}"]')
        assert len(matches)==1 and len(cards)<=4,(source,target,len(cards))
        assert matches[0].h3.get_text(' ',strip=True)==t.main.h1.get_text(' ',strip=True),(source,target,'title')
        assert matches[0].select_one('small bdi').get_text(strip=True)==LABELS[index[lang][target][1]],(source,target,'book label')
    print('V13_3_EDITORIAL_LINKS',json.dumps({'reading_pages':len(paths),'targets_before':len(low),'targets_after':sum(len(new[t])<=1 for t in paths),'added':len(added),'removed':len(removed),'min_inbound':min(len(new[t]) for t in paths)},ensure_ascii=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',required=True);a=p.parse_args();verify(a.base)
