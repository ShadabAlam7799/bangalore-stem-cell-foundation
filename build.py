"""Render the bilingual, crawlable site into dist for both hosting modes."""

import json
import os
import shutil
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader, StrictUndefined

OUT = Path("dist")
ROOT = os.getenv("SITE_URL", "https://bangalorestemcellfoundation.com").rstrip("/")
ROUTES = json.loads(Path("content/routes.json").read_text())
AREAS = ["neuro", "pancreas", "fertility", "skin"]
SCIENCE = ["biology", "regen", "evidence", "ethics"]
STUDIES = ["publications", "studies", "collab", "updates"]
VISIT = ["journey", "travel", "ifaq"]
GULF = dict(
    zip(
        ["uae", "saudi", "qatar", "kuwait", "bahrain", "oman"],
        ["971", "966", "974", "965", "973", "968"],
    )
)
ARTICLES = dict(
    zip(
        [
            "cellstory",
            "neurostory",
            "betastory",
            "fertilitystory",
            "agingstory",
            "news",
        ],
        ["science", *AREAS, "research"],
    )
)
GROUPS = {
    "focus": AREAS,
    "research": STUDIES,
    "international": VISIT,
    "gcc": GULF,
    "insights": ARTICLES,
    "science": SCIENCE,
}
MENU = {
    "about": ["leadership", "contact"],
    "focus": AREAS,
    "research": [*STUDIES, "science"],
    "clinical": ["science", *SCIENCE, "faq"],
    "international": ["gcc", *VISIT],
    "insights": [],
}
REFS = {
    "rao": ("Dr Rao Medical Center", "https://drraocenter.com/why-dr-rao/"),
    "celldna": ("CellDNA India", "https://celldnaindia.com/لماذا-الدكتور-راو؟/"),
    "nih": (
        "NIH · Stem Cell Basics",
        "https://stemcells.nih.gov/info/basics/stc-basics/",
    ),
    "mayo": (
        "Mayo Clinic · Stem cells",
        "https://www.mayoclinic.org/tests-procedures/bone-marrow-transplant/in-depth/stem-cells/art-20048117",
    ),
    "fda": (
        "FDA · Regenerative medicine safety (US)",
        "https://www.fda.gov/vaccines-blood-biologics/consumers-biologics/important-patient-and-consumer-information-about-regenerative-medicine-therapies",
    ),
    "icmr": (
        "ICMR · Spinal cord injury evidence review (India, 2021)",
        "https://www.icmr.gov.in/icmrobject/custom_data/pdf/resource-guidelines/Evidence_Based_Status_of_SCT_for_Spinal_Cord_Injury.pdf",
    ),
    "neural": (
        "NINDS · The Life and Death of a Neuron",
        "https://www.ninds.nih.gov/health-information/public-education/brain-basics/brain-basics-life-and-death-neuron",
    ),
    "brain": (
        "NCBI Bookshelf · Stem Cell Biology and the Brain",
        "https://www.ncbi.nlm.nih.gov/books/NBK435799/",
    ),
    "diabetes": (
        "NIDDK · Diabetes",
        "https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes",
    ),
    "beta": (
        "NIDDK · Pancreatic Islet Transplantation",
        "https://www.niddk.nih.gov/health-information/diabetes/overview/insulin-medicines-treatments/pancreatic-islet-transplantation",
    ),
    "who": (
        "WHO · Infertility",
        "https://www.who.int/news-room/fact-sheets/detail/infertility",
    ),
    "ed": (
        "NIDDK · Erectile dysfunction",
        "https://www.niddk.nih.gov/health-information/urologic-diseases/erectile-dysfunction/diagnosis",
    ),
    "aging": (
        "WHO · Ageing and health",
        "https://www.who.int/news-room/fact-sheets/detail/ageing-and-health",
    ),
    "skin": (
        "NCBI Bookshelf · Epidermis and its renewal",
        "https://www.ncbi.nlm.nih.gov/books/NBK26865/",
    ),
    "nia": (
        "NIA · Cellular senescence",
        "https://www.nia.nih.gov/news/does-cellular-senescence-hold-secrets-healthier-aging",
    ),
    "paper": (
        "PubMed · Takahashi & Yamanaka (2006)",
        "https://pubmed.ncbi.nlm.nih.gov/16904174/",
    ),
    "trial": ("ClinicalTrials.gov", "https://clinicaltrials.gov/"),
    "visa": ("India Visa Online", "https://www.indianvisaonline.gov.in/visa/"),
    "numbers": (
        "ITU · International calling codes",
        "https://www.itu.int/ITU-T/inr/nnp/",
    ),
}
CITATIONS = {
    "leadership": "rao celldna",
    "neuro": "brain neural icmr",
    "pancreas": "diabetes beta",
    "fertility": "who ed",
    "skin": "skin nia aging",
    "publications": "paper",
    "studies": "trial",
    "updates": "trial",
    "clinical": "mayo fda trial",
    "research": "trial paper",
    "ethics": "fda trial",
    "evidence": "trial fda",
    "faq": "nih mayo",
    "science": "nih mayo",
    "biology": "nih",
    "regen": "nih mayo",
    "travel": "visa",
    "international": "visa",
}
ALTS = {
    "dr-v-rao": ("Dr. V Rao at his desk", "الدكتور في راو في مكتبه"),
    "dr-v-rao-portrait": ("Dr. V Rao", "الدكتور في راو"),
    "cell": ("A translucent cell suspended in fluid", "رسم لخلية شفافة معلقة في سائل"),
    "neuro": ("Branching nerve cell", "خلية عصبية متفرعة"),
    "pancreas": ("Illustration of pancreatic islets", "رسم لجزر البنكرياس"),
    "skin": ("Layers of skin tissue", "طبقات أنسجة الجلد"),
    "fertility": (
        "Illustration of sperm cells and an ovum",
        "رسم لحيوانات منوية وبويضة",
    ),
    "city": ("Illustrated view of Bangalore", "مشهد تعبيري لمدينة بنغالور"),
    "lab": (
        "Illustrative scene of a researcher at a microscope",
        "صورة توضيحية لباحثة أمام المجهر",
    ),
    "dish": ("Droplet above a laboratory dish", "قطرة فوق طبق مخبري"),
    "desk": (
        "Illustrative scene of visitors speaking with a coordinator",
        "صورة توضيحية لزوار يتحدثون مع منسقة",
    ),
}


def render_language(template, lang):
    ar = lang == "ar"

    def t(en, arabic):
        return arabic if ar else en

    def link(key, language=lang):
        return ("/ar" if language == "ar" else "") + ROUTES[key]

    def img(name):
        if name not in ALTS:
            raise ValueError(name)
        return "/static/images/" + name + ".webp"

    def alt(name):
        return t(*ALTS[name])

    def pretty(value):
        d = date.fromisoformat(value)
        months = [
            "يناير",
            "فبراير",
            "مارس",
            "أبريل",
            "مايو",
            "يونيو",
            "يوليو",
            "أغسطس",
            "سبتمبر",
            "أكتوبر",
            "نوفمبر",
            "ديسمبر",
        ]
        return t(d.strftime("%d %B %Y"), f"{d.day} {months[d.month - 1]} {d.year}")

    pages = {
        k: json.loads(Path(f"content/{lang}/{k}.json").read_text(encoding="utf8"))
        for k in ROUTES
    }
    org = t("Bangalore Stem Cell Foundation", "مؤسسة بنغالور للخلايا الجذعية")
    doctor = {
        "@type": "Person",
        "@id": ROOT + link("leadership", "en") + "#dr-v-rao",
        "name": t("Dr. V Rao", "الدكتور في راو"),
        "jobTitle": t("Consultant", "استشاري"),
        "affiliation": {
            "@type": "Organization",
            "name": t("Dr Rao Medical Center", "مركز الدكتور راو الطبي"),
            "url": "https://drraocenter.com/",
            "telephone": "+91 94835 38500",
            "email": "drraocenter@gmail.com",
            "address": t(
                "531, 2nd Main Road, 2nd Stage, Doddigunta, Indiranagar, Bangalore 560038, India",
                "٥٣١، الطريق الرئيسي الثاني، المرحلة الثانية، دوديغونتا، إنديراناغار، بنغالور ٥٦٠٠٣٨، الهند",
            ),
        },
        "url": ROOT + link("leadership"),
        "image": ROOT + img(pages["leadership"]["image"]),
        "description": pages["leadership"]["intro"],
    }
    for key, p in pages.items():
        parent = next((k for k, v in GROUPS.items() if key in v), None)
        topic = ARTICLES.get(key, key)
        crumbs = (
            ["home"] + ([parent] if parent else []) + ([key] if key != "home" else [])
        )
        canonical = ROOT + link(key)
        title = p.get("seo_title") or (
            org if key == "home" else p["title"] + " | " + org
        )
        desc = p.get("description") or p["intro"]
        organization = {
            "@type": "Organization",
            "@id": ROOT + "/#org",
            "name": org,
            "url": ROOT + "/",
            "logo": ROOT + "/static/mark.svg",
        }
        website = {
            "@type": "WebSite",
            "@id": ROOT + "/#site",
            "name": org,
            "url": ROOT + "/",
            "publisher": {"@id": organization["@id"]},
        }
        medical = topic in AREAS + SCIENCE + ["science", "clinical", "faq"]
        kind = {"about": "AboutPage", "contact": "ContactPage"}.get(
            key, "MedicalWebPage" if medical else "WebPage"
        )
        page = {
            "@type": kind,
            "name": title,
            "url": canonical,
            "inLanguage": lang,
            "description": desc,
            "isPartOf": {"@id": website["@id"]},
            "image": ROOT + img(p["image"]),
            "datePublished": p["published"],
            "dateModified": p["updated"],
            "author": {"@id": organization["@id"]},
        }
        graph = [organization, website, page]
        if key == "leadership":
            page["@type"] = "ProfilePage"
            page["mainEntity"] = {"@id": doctor["@id"]}
            graph.append(doctor)
        if key in ARTICLES:
            graph.append(
                {
                    **page,
                    "@type": "Article",
                    "headline": p["title"],
                    "mainEntityOfPage": canonical,
                }
            )
        if key != "home":
            graph.append(
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": n,
                            "name": pages[k]["title"],
                            "item": ROOT + link(k),
                        }
                        for n, k in enumerate(crumbs, 1)
                    ],
                }
            )
        schema = {"@context": "https://schema.org", "@graph": graph}
        refs = [
            REFS[x]
            for x in (
                "visa numbers" if key in GULF else CITATIONS.get(topic, "")
            ).split()
        ]
        directory = OUT / link(key).strip("/")
        directory.mkdir(parents=True, exist_ok=True)
        related_articles = sorted(
            [k for k in ARTICLES if k != key], key=lambda k: ARTICLES[k] != topic
        )[:3]
        html = template.render(
            doctor=doctor,
            lang=lang,
            ar=ar,
            t=t,
            link=link,
            img=img,
            alt=alt,
            pretty=pretty,
            pages=pages,
            org=org,
            key=key,
            p=p,
            topic=topic,
            crumbs=crumbs,
            canonical=canonical,
            title=title,
            desc=desc,
            medical=medical,
            schema=schema,
            refs=refs,
            related_articles=related_articles,
            root=ROOT,
            menu=MENU,
            areas=AREAS,
            science=SCIENCE,
            studies=STUDIES,
            visit=VISIT,
            gulf=GULF,
            articles=ARTICLES,
            groups=GROUPS,
        )
        (directory / "index.html").write_text(html, encoding="utf8")
        yield f"<url><loc>{canonical}</loc><lastmod>{p['updated']}</lastmod></url>"


def build():
    if urlsplit(ROOT).scheme not in ("http", "https") or urlsplit(ROOT).path:
        raise ValueError("SITE_URL must be an origin")
    env = Environment(
        loader=FileSystemLoader("templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("site.html")
    if OUT.is_symlink() or OUT.is_junction():
        raise ValueError("Build directory must not be a link")
    if OUT.is_dir():
        shutil.rmtree(OUT)
    shutil.copytree("static", OUT / "static")
    (OUT / "static/_headers").replace(OUT / "_headers")
    rows = [row for lang in ["en", "ar"] for row in render_language(template, lang)]
    (OUT / "sitemap.xml").write_text(
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(rows)
        + "</urlset>",
        encoding="utf8",
    )
    (OUT / "robots.txt").write_text(
        f"User-agent: *\nDisallow: /api/\nSitemap: {ROOT}/sitemap.xml\n"
    )
    (OUT / "404.html").write_text(
        env.get_template("404.html").render(), encoding="utf8"
    )


if __name__ == "__main__":
    build()
