"""Whole questions bound to a specific product family and evidence section."""

from app.agent.policy import normalize

# These are fictional-store policy forms. Never match substrings or override the router.
GENERAL = {
    "care": (
        "how do i clean {}",
        "how should i care for {}",
        "how do i care for {}",
        "how do i wash {}",
    ),
    "specs": ("what are the specifications for {}", "what are the specs for {}"),
    "compatibility": ("what accessories fit {}",),
}

# Every family has a different set of documented attributes.
ATTRIBUTES = {
    "PK": {
        "specs": ("how much does {} weigh empty", "what is the empty weight of {}"),
        "compatibility": (
            "which cover fits {} in a downpour",
            "which rain cover fits {}",
            "what rain cover should i buy for {}",
            "what size hydration reservoir fits {}",
            "what rain cover fits {}",
            "which rain cover should i get for {}",
        ),
    },
    "JK": {"compatibility": ("which liner fits {}", "what liner fits {}")},
    "TP": {"specs": ("what is the collapsed length of {}", "how long is {} when collapsed")},
    "FL": {"compatibility": ("which hood fits {}", "what hood fits {}")},
    "MG": {"compatibility": ("which lid fits {}", "is the lid for {} leakproof")},
    "BT": {"compatibility": ("what length laces fit {}", "which laces fit {}")},
    "SK": {"specs": ("what percentage of {} is merino wool", "what shoe sizes does {} fit")},
    "DF": {"compatibility": ("which shoulder strap fits {}",)},
    "HL": {"specs": ("how many lumens does {} produce on high",)},
    "TN": {"compatibility": ("which groundsheet fits {}", "what footprint fits {}")},
}


def covered(question, source, title=None):
    product, section = source.split("#", 1)
    family = product.split("-")[0]
    if family not in ATTRIBUTES or section not in GENERAL:
        return False
    forms = GENERAL[section] + ATTRIBUTES[family].get(section, ())
    query = normalize(question)
    for identity in (product, title):
        if identity:
            name = normalize(identity)
            for reference in (name, "my " + name, "the " + name):
                if any(query == form.format(reference) for form in forms):
                    return True
    return False
