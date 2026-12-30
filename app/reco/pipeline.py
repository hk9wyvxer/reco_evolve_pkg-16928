"""Unified discovery pipeline over search and recommendation."""

from .models import Page
from .ranker import rank_search
from .text import tokenize


def suggest_query(index, query):
    return None


def discover(index, query="", profile=None, filters=None, limit=10, offset=0):
    if not tokenize(query):
        return Page(results=(), total=0, next_offset=None, suggestion=None)
    ranked = rank_search(index, query, profile=profile, filters=filters, limit=limit)
    return Page(results=tuple(ranked), total=len(ranked), next_offset=None, suggestion=None)
