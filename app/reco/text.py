"""Text handling for catalog fields and shopper queries."""

import re

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return _TOKEN_RE.findall(str(text).lower())


def expand_terms(terms):
    return list(terms)


def phrase_of(text):
    return " ".join(tokenize(text))
