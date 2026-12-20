"""Regenerate the fictional catalog and independent retrieval labels offline."""

import json
from itertools import product
from pathlib import Path

from evals.product_fixtures import FAMILIES

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ("specs", "compatibility", "care")
SERIES = ("Alder", "Birch", "Cedar", "Elm", "Pine")


def product_doc(prefix, family, build, variant):
    sku = f"{prefix}-{100 + build * 5 + variant}"
    size = family.sizes.split("|")[variant - 1]
    title = f"{family.name} {SERIES[build]} {size}"
    fields = dict(
        material=family.builds.split("|")[build],
        size=size,
        build=build + 1,
        weight=320 + 55 * variant + 85 * build,
        bladder=1 + variant // 2,
        chest=86 + 8 * variant + build,
        folded=48 + variant * 2 + build,
        diameter=10 + variant,
        length=58 + 2 * variant + build,
        rim=70 + variant * 4 + build,
        foot=240 + 7 * variant + build,
        lace=110 + 10 * variant,
        build_mm=3 + build / 2,
        wool=75 - 5 * build,
        height=10 + 2 * variant + build,
        opening=39 + 6 * variant + build,
        lamp=48 + 6 * variant + build * 5,
        strap=16 + 2 * variant,
        width=20 + 63 * variant,
        long=210 + 5 * build,
    )
    sections = {name: f"{title} ({sku}). " + getattr(family, name).format(**fields) for name in TOPICS}
    return document(sku, title, family.name, sections)


def document(key, title, category, sections, visibility="public", status="active"):
    return dict(
        id=key, title=title, category=category, visibility=visibility, status=status, sections=sections
    )


GUIDES = [
    (
        "PACK",
        "Measuring a backpack torso",
        "Measure from the prominent bone at the base of your neck to the line between the tops of your hip bones. Match this torso length to the backpack fit chart.",
        "How do I measure my back to fit a pack?",
    ),
    (
        "ZIP",
        "Freeing a snagged zipper",
        "For fabric trapped in a zipper, stop pulling forward. Ease the slider back while gently drawing the fabric away from the teeth.",
        "The zip caught my lining. How do I free it?",
    ),
    (
        "TENT",
        "Reducing tent condensation",
        "For condensation inside the tent, open opposing vents and leave a gap between the rainfly and inner wall. Keep damp clothing outside the sleeping compartment.",
        "Why is the inside of my tent wet even when it hasn't rained?",
    ),
    (
        "BUCKLE",
        "Measuring replacement buckles",
        "Measure flat webbing across its width to size a replacement buckle. Replace both halves together because latch shapes differ.",
        "Do I measure the strap or the plastic clip for a new buckle?",
    ),
    (
        "FOOT",
        "Measuring for hiking footwear",
        "For hiking footwear, measure both feet standing in your hiking socks. Use the longer heel-to-toe measurement with the model's size chart.",
        "Which foot should I measure if my feet are different sizes?",
    ),
    (
        "BOTTLE",
        "Bottle seal troubleshooting",
        "When a bottle cap drips, check for a twisted or missing silicone seal. Seat the clean ring flat in the cap groove before testing with cool water.",
        "My bottle drips around the cap. What should I check first?",
    ),
    (
        "WOOL",
        "Removing wool pills",
        "To remove pills on wool knitwear, lay the garment flat and gently lift loose fibers with a sweater comb. Avoid pulling attached loops.",
        "My wool sweater has fuzzy little balls. How do I get them off?",
    ),
    (
        "PACKING",
        "Balancing a hiking pack",
        "Pack dense items close to your back and centered between the shoulder straps. Balance the two side pockets to reduce sideways pull.",
        "My loaded hiking pack keeps pulling to one side. Where should heavy gear go?",
    ),
]


def sample(question, expected, split):
    return dict(question=question, expected=expected, split=split)


def generate():
    documents, cases = [], []
    for (prefix, family), build, variant in product(FAMILIES.items(), range(5), range(1, 6)):
        doc = product_doc(prefix, family, build, variant)
        documents.append(doc)
        if variant in (1, 4):
            split = "dev" if variant == 1 else "test"
            index = (build + variant) % 3
            ref = doc["title"] if build % 2 else doc["id"]
            question = family.questions[index].format(x=ref)
            cases.append(sample(question, doc["id"] + "#" + TOPICS[index], split))
    for i, (key, title, text, question) in enumerate(GUIDES):
        doc = document("GUIDE-" + key, title, "Guides", {"instructions": text})
        documents.append(doc)
        cases.append(sample(question, doc["id"] + "#instructions", "dev" if i % 2 == 0 else "test"))
    documents.extend(
        [
            document(
                "STAFF-QA",
                "Factory defect grading",
                "Internal",
                {"inspection": "The factory defect grading code for an uneven seam is QA-C."},
                visibility="staff",
            ),
            document(
                "OLD-PK",
                "Discontinued Trail daypack",
                "Archive",
                {"compatibility": "The old PK-099 daypack took a Nimbus rain cover."},
                status="retired",
            ),
        ]
    )
    for split, questions in {
        "dev": [
            "What is the factory defect grading code for an uneven seam?",
            "Who won the baseball game?",
            "How much is PK-999?",
            "Which model is best?",
        ],
        "test": [
            "Which rain cover does the old PK-099 use?",
            "Track the refund on TH-4001",
            "What is the capital of Italy?",
            "How long is the lifetime warranty on JK-999?",
        ],
    }.items():
        cases.extend(sample(q, None, split) for q in questions)
    return documents, cases


def serialize(rows):
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


if __name__ == "__main__":
    docs, labels = generate()
    (ROOT / "data/knowledge.jsonl").write_text(serialize(docs), encoding="utf-8")
    (ROOT / "evals/retrieval.jsonl").write_text(serialize(labels), encoding="utf-8")
