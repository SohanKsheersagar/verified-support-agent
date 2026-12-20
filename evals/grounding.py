"""Three claims per fictional premise. Order follows the pinned NLI label map."""

from collections import Counter
from time import perf_counter

from app.agent.grounding import LABELS, assess
from evals.benchmark import latency

CASES = [
    (
        "A rain cover costs $7.95.",
        "The cover costs $9.75.",
        "The rain cover costs $7.95.",
        "It is blue.",
    ),
    (
        "The fleece is final sale.",
        "The fleece is not final sale.",
        "This fleece is a final sale item.",
        "It has a hood.",
    ),
    (
        "Gift wrapping is available at checkout.",
        "No gift wrapping is offered.",
        "We offer gift wrapping.",
        "Wrapping is free.",
    ),
    (
        "The sleeve holds 2 L of water.",
        "The sleeve holds 2 ml of water.",
        "Its capacity is 2 L.",
        "The sleeve is washable.",
    ),
    (
        "The pack weighs 540 g empty.",
        "It weighs 540 kg empty.",
        "The empty pack weighs 540 g.",
        "The pack has a laptop pocket.",
    ),
    (
        "Only unused items can be returned.",
        "Used items are eligible for returns.",
        "Returns require unused items.",
        "Shipping is free.",
    ),
    (
        "Your parcel was delivered yesterday.",
        "Your parcel is still in transit.",
        "Your package arrived yesterday.",
        "Your neighbor signed for it.",
    ),
    (
        "The return window is 30 days.",
        "The return window is 60 days.",
        "You have 30 days to return it.",
        "Your return was approved.",
    ),
    (
        "Staff declined the refund.",
        "Staff approved the refund.",
        "The team rejected the refund.",
        "The package was lost.",
    ),
    (
        "The jacket must be air dried.",
        "You must not air dry the jacket.",
        "Air drying is required.",
        "The jacket is waterproof.",
    ),
]


def run():
    assess("The tent is red.", "It is red.")
    counts, supported, times = Counter(), Counter(), []
    for evidence, *sentences in CASES:
        start = perf_counter()
        result = assess(evidence, " ".join(sentences))
        times.append(1000 * (perf_counter() - start))
        for label, claim in zip(LABELS, result["claims"], strict=True):
            counts[label, claim["label"]] += 1
            if claim["label"] == "entailment" and claim["numbers_ok"]:
                supported[label] += 1
            if claim["label"] != label:
                print(label, claim["label"], claim["text"], claim["numbers_ok"])
    print("Expected / predicted", *LABELS, "supported_after_quantity_check")
    for label in LABELS:
        print(label, *(counts[label, prediction] for prediction in LABELS), supported[label])
    print("Warm three-sentence p50 / p95 ms", latency(times))


if __name__ == "__main__":
    run()
