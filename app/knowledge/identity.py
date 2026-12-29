"""Resolve model, size and family from approved catalog titles, separately from intent."""

import re
from collections import defaultdict
from difflib import get_close_matches
from functools import lru_cache

from app.knowledge.ranking import CODE, identify

# Product nouns used by the catalog. They can disambiguate a named variant, never a request.
NOUNS = {"pack": "daypack", "backpack": "daypack", "cup": "mug", "duffle": "duffel"}
SIZES = dict(zip("one two three four five".split(), "12345"))


def words(text):
    text = text.casefold().replace("–", "-")
    return re.findall(r"[a-z]+|\d+(?:-\d+)?", text)


@lru_cache(maxsize=1)
def variants(entries):
    families, models, sizes = defaultdict(set), defaultdict(set), defaultdict(set)
    for sku, title in entries:
        if sku.startswith("GUIDE-"):
            continue
        family, model, size = title.casefold().replace("–", "-").rsplit(" ", 2)
        for word in {family.split()[0], family.split()[-1]}:
            families[word].add(sku)
        models[model].add(sku)
        sizes[size].add(sku)
    return families, models, sizes


def resolve(question, titles):
    explicit, focus = identify(question, titles)
    families, models, sizes = variants(tuple(titles.items()))
    tokens = words(CODE.sub(" ", question))
    names = set(tokens) & models.keys()
    if not names:
        return explicit, focus, False
    if len(names) > 1:
        return explicit, focus, True
    name = names.pop()
    candidates = models[name]
    matched = {name}
    index = tokens.index(name)
    nearby = tokens[max(0, index - 3) : index + 4]
    for word in nearby:
        noun = NOUNS.get(word, word)
        if noun not in families and len(noun) >= 5 and not explicit:
            close = get_close_matches(noun, families, n=2, cutoff=0.88)
            if len(close) == 1:
                noun = close[0]
        if noun in families:
            matched.add(word)
            candidates = candidates & families[noun]
    # A measurement elsewhere in the question must not select a different size.
    size_words = {w for w in nearby if w in sizes}
    if "person" in tokens:
        size_words.update(SIZES[w] for w in tokens if w in SIZES)
    valid = {w for w in size_words if candidates & sizes[w]}
    if len(valid) == 1:
        size = valid.pop()
        candidates = candidates & sizes[size]
        matched.add(size)
    elif valid or size_words:
        return explicit, focus, True
    if explicit:
        return explicit, focus, not explicit.issubset(candidates)
    if len(candidates) != 1:
        return set(), focus, True
    return candidates, " ".join(w for w in tokens if w not in matched), False
