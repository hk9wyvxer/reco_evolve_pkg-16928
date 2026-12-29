"""Baseline text handling. Deliberately naive.

Known gaps the evolution must close: stopwords stay in the stream,
plurals do not match singulars, and synonyms are unknown.
"""

import re

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return _TOKEN_RE.findall(str(text).lower())


def expand_terms(terms):
    return list(terms)


def phrase_of(text):
    return " ".join(tokenize(text))
