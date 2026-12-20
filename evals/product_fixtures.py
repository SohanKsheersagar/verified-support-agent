"""Synthetic engineering data. Five constructions and five sizes per gear family."""

from typing import NamedTuple


class Family(NamedTuple):
    name: str
    builds: str
    sizes: str
    specs: str
    compatibility: str
    care: str
    questions: tuple[str, str, str]


FAMILIES = {
    "PK": Family(
        "Trail daypack",
        "ripstop|ballistic nylon|waxed canvas|recycled polyester|grid nylon",
        "12|16|20|24|28",
        "The {material} pack holds {size} liters and weighs {weight} g empty.",
        "For a rain cover, choose the Cloud C{size} series. The hydration sleeve fits a {bladder} L reservoir.",
        "Remove the frame sheet and clean the {material} shell with a damp cloth. Hang upside down to drain.",
        (
            "How many litres can I fit in {x}?",
            "Which cover fits {x} in a downpour?",
            "Can I clean mud off {x}?",
        ),
    ),
    "JK": Family(
        "Alpine rain jacket",
        "nylon|polyester|stretch nylon|ripstop|laminated twill",
        "XS|S|M|L|XL",
        "The {material} shell in size {size} measures {chest} cm around the chest with the zipper closed.",
        "The zip-in liner uses the J{build} track. Choose a size {size} liner with that track.",
        "Close all zippers before washing the {material} shell. Follow the care label and hang away from direct heat.",
        (
            "What's the chest circumference of {x}?",
            "What inner layer zips into {x}?",
            "How should I wash {x}?",
        ),
    ),
    "TP": Family(
        "Canyon trekking poles",
        "aluminum|carbon composite|steel|anodized aluminum|hybrid carbon",
        "105|110|115|120|125",
        "The {material} pair extends to {size} cm and collapses to {folded} cm.",
        "Use the Twist B{build} threaded basket and a {diameter} mm rubber tip. Push-on baskets won't attach.",
        "Separate the {material} shaft sections after wet hikes. Dry them fully before closing the locks.",
        (
            "How short does {x} get when folded?",
            "Does {x} accept push on snow baskets?",
            "What do I do with {x} after hiking in rain?",
        ),
    ),
    "FL": Family(
        "Summit fleece",
        "microfleece|grid fleece|sherpa|brushed fleece|stretch fleece",
        "XS|S|M|L|XL",
        "The {material} midlayer has a back length of {length} cm in size {size}.",
        "Use the F{build} snap hood in size {size}. The neckline has no zipper for an attached shell.",
        "Wash the {material} inside out on a gentle cycle. Avoid fabric softener and dry flat.",
        ("How long is {x} down my back?", "Can I attach a hood to {x}?", "Is softener okay for {x}?"),
    ),
    "MG": Family(
        "Camp mug",
        "stainless steel|titanium|enamel steel|ceramic|aluminum",
        "250|300|350|400|500",
        "The {material} cup holds {size} ml to the fill mark and has a {rim} mm rim.",
        "The matching splash lid is the Seal M{rim} with gasket type G{build}. It isn't leakproof.",
        "Hand wash the {material} cup and dry the rim. Remove the lid gasket and rinse it separately.",
        (
            "How much coffee fits in {x}?",
            "What replacement lid goes on {x}?",
            "How do I wash the gasket on {x}?",
        ),
    ),
    "BT": Family(
        "Ridge boots",
        "suede|full grain leather|mesh|nubuck|synthetic leather",
        "38|39|40|41|42",
        "This {material} boot in EU {size} has a removable insole measuring {foot} mm heel to toe.",
        "Use round {lace} cm laces with a maximum diameter of {build_mm} mm to fit the eyelets.",
        "Brush dry soil off the {material} upper and remove the footbed. Air dry away from radiators.",
        (
            "What is the footbed length on {x}?",
            "How long should spare shoelaces for {x} be?",
            "Can I dry {x} on a radiator?",
        ),
    ),
    "SK": Family(
        "Merino socks",
        "thin knit|padded|ribbed|mesh knit|double knit",
        "34–35|36–37|38–39|40–41|42–43",
        "This {material} pair fits EU shoe sizes {size} and contains {wool}% merino wool.",
        "The {height} cm cuff is measured from the heel. Use with boot collars below that height to keep the cuff visible.",
        "Wash the {material} wool blend by hand in cool water. Reshape the heel and lay flat to dry.",
        (
            "How much wool is in {x}?",
            "Will the cuff of {x} show above my hiking boots?",
            "How do I launder {x}?",
        ),
    ),
    "DF": Family(
        "Canvas duffel",
        "waxed|plain weave|coated|recycled|heavy cotton",
        "30|40|50|60|70",
        "The {material} canvas bag holds {size} liters. Its main opening is {opening} cm long.",
        "The compatible shoulder strap uses {diameter} mm gate clips on both ends. Select strap kit D{build}.",
        "Spot clean the {material} canvas with a damp sponge. Keep the bag open while the lining dries.",
        (
            "How wide is the opening on {x}?",
            "Which shoulder strap do I order for {x}?",
            "How can I get dirt off {x}?",
        ),
    ),
    "HL": Family(
        "Headlamp",
        "polycarbonate|aluminum|ABS|reinforced nylon|silicone coated",
        "150|200|250|300|350",
        "The {material} lamp outputs {size} lumens on high and weighs {lamp} g without batteries.",
        "The detachable headband uses an H{build} buckle and {strap} mm webbing. The older H0 band won't clip in.",
        "Detach the fabric band to hand wash it. Wipe the {material} housing with a soft cloth without immersing it.",
        (
            "How bright is {x} at maximum?",
            "Will my old H0 band clip into {x}?",
            "Can I submerge {x} for cleaning?",
        ),
    ),
    "TN": Family(
        "Haven tent",
        "silnylon|polyester|ripstop|cotton blend|silpoly",
        "1|2|3|4|5",
        "The {material} shelter sleeps {size}. Its floor measures {width} by {long} cm.",
        "Use the matching Haven footprint FP{build}-{size}. Other generations have different corner loops.",
        "Pitch the {material} fly in shade to dry before storage. Clear grit from the pole ends with a soft brush.",
        (
            "How big is the floor of {x}?",
            "Which groundsheet works with {x}?",
            "How do I store {x} after a rainy weekend?",
        ),
    ),
}
