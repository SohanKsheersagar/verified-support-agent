"""Complete manual questions allowed after routing and accepted retrieval."""

from app.agent.policy import normalize


def measurements(*attributes):
    return tuple(
        f"{request} the {attribute} {link} {{}}"
        for attribute in attributes
        for request in ("what is", "what's", "can you tell me", "could you tell me")
        for link in ("of", "for", "on")
    )


def accessories(*items):
    return tuple(
        f"{request} {item} {verb} {{}}"
        for item in items
        for request in ("what", "which")
        for verb in (
            ("fit", "work with", "are compatible with", "should i buy for", "do i need for")
            if item.endswith("s")
            else ("fits", "works with", "is compatible with", "should i buy for", "do i need for")
        )
    )


GENERAL = {
    "care": tuple(
        f"how {aux} i {action} {{}}"
        for aux in ("do", "can", "should")
        for action in ("clean", "care for", "wash")
    ),
    "specs": ("what are the specifications for {}", "what are the specs for {}"),
    "compatibility": ("what accessories fit {}",),
}

# Only attributes documented across every variant of the corresponding product family.
VOLUME = measurements("capacity", "volume") + tuple(
    f"how many {unit} does {{}} hold" for unit in ("litres", "liters")
)
ATTRIBUTES = {
    "PK": {
        "specs": VOLUME + measurements("empty weight") + ("how much does {} weigh empty",),
        "compatibility": accessories("rain cover", "hydration reservoir")
        + (
            "which cover fits {} in a downpour",
            "what size hydration reservoir fits {}",
            "which rain cover should i get for {}",
        ),
    },
    "JK": {
        "specs": measurements("chest circumference", "chest measurement"),
        "compatibility": accessories("liner", "zip-in liner"),
    },
    "TP": {
        "specs": measurements("collapsed length", "extended length", "folded length")
        + ("how long is {} when collapsed", "how long is {} when folded"),
        "compatibility": accessories("basket", "baskets", "rubber tips")
        + ("do push-on baskets fit {}", "what size rubber tips fit {}"),
    },
    "FL": {
        "specs": measurements("back length"),
        "compatibility": accessories("hood", "snap hood"),
        "care": ("can i use fabric softener on {}", "how should i dry {}"),
    },
    "MG": {
        "specs": measurements("capacity", "rim diameter") + ("how much does {} hold",),
        "compatibility": accessories("lid", "splash lid", "replacement lid", "gasket")
        + ("is the lid for {} leakproof",),
        "care": ("how do i clean the gasket on {}",),
    },
    "BT": {
        "specs": measurements("footbed length", "insole length"),
        "compatibility": accessories("laces", "shoelaces", "replacement laces")
        + ("what length laces fit {}", "how long are the laces for {}"),
        "care": ("how should i dry {}", "can i dry {} near a radiator"),
    },
    "SK": {
        "specs": measurements("merino wool content")
        + (
            "what percentage of {} is merino wool",
            "what shoe sizes does {} fit",
            "how much merino wool is in {}",
        ),
        "compatibility": measurements("cuff height"),
        "care": ("how should i dry {}",),
    },
    "DF": {
        "specs": VOLUME + measurements("opening length"),
        "compatibility": accessories("strap", "shoulder strap"),
        "care": ("how do i spot clean {}",),
    },
    "HL": {
        "specs": measurements("weight without batteries")
        + (
            "how many lumens does {} produce on high",
            "how bright is {} on high",
            "how much does {} weigh without batteries",
        ),
        "compatibility": accessories("headband", "replacement headband"),
        "care": ("can i immerse {} in water", "how do i clean the headband on {}"),
    },
    "TN": {
        "specs": measurements("sleeping capacity")
        + (
            "what are the floor dimensions of {}",
            "how many people can sleep in {}",
            "how many people does {} sleep",
        ),
        "compatibility": accessories("groundsheet", "footprint"),
        "care": ("how should i dry {} before storage",),
    },
}


def covered(question, source, title=None):
    product, section = source.split("#", 1)
    family = product.split("-")[0]
    if family not in ATTRIBUTES or section not in GENERAL:
        return False
    forms = GENERAL[section] + ATTRIBUTES[family].get(section, ())
    query = normalize(question).replace("’", "'").removeprefix("please ").removesuffix(" please")
    for identity in (product, title):
        if identity:
            name = normalize(identity)
            for reference in (name, "my " + name, "the " + name):
                if any(query == form.format(reference) for form in forms):
                    return True
    return False
