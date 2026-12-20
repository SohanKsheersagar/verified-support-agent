"""BM25 postings, reciprocal rank fusion, and section-aware semantic reranking."""

import math
import re
from collections import Counter, defaultdict

CODE = re.compile(r"\b[a-z]{2}-\d{3,}\b", re.I)


def tokens(text):
    return re.findall(r"\w+(?:-\w+)*", text.casefold())


class BM25:
    def __init__(self, documents):
        self.postings = defaultdict(list)
        rows = [tokens(doc) for doc in documents]
        mean = sum(map(len, rows)) / len(rows)
        counts = Counter(term for row in rows for term in set(row))
        for index, row in enumerate(rows):
            length = 1.2 * (0.25 + 0.75 * len(row) / mean)
            for term, frequency in Counter(row).items():
                idf = math.log((len(rows) + 1) / (counts[term] + 0.5))
                weight = idf * frequency * 2.2 / (frequency + length)
                self.postings[term].append((index, weight))

    def score(self, query):
        scores = Counter()
        for token in sorted(set(tokens(query))):
            for index, weight in self.postings.get(token, ()):
                scores[index] += weight
        return scores


def fuse(*rankings, k=60):
    scores = Counter()
    for ranking in rankings:
        for position, index in enumerate(ranking, 1):
            scores[index] += 1 / (k + position)
    return scores


def identify(question, titles):
    """Recognize a full catalog title or SKU as a constraint on candidate documents."""
    codes = {code.upper() for code in CODE.findall(question)}
    query = CODE.sub("", question).casefold()
    for key, title in titles.items():
        name = title.casefold()
        if not key.startswith("GUIDE-") and re.search(r"\b" + re.escape(name) + r"\b", query):
            codes.add(key)
            query = query.replace(name, "")
    return codes, " ".join(query.split())


def focus_text(key, item):
    sku, section = key.split("#")
    if section == "instructions":
        return item["title"] + ". " + item["answer"]
    # A shared product name can dominate the actual requested attribute.
    text = item["answer"].removeprefix(f'{item["title"]} ({sku}). ')
    return section + ". " + text
