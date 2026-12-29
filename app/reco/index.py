"""Baseline index. Only exact title words are indexed."""

from collections import Counter

from .text import tokenize


class SearchIndex:
    def __init__(self, items=()):
        self._items = {}
        self._postings = {}
        for item in items:
            self.add(item)

    def __len__(self):
        return len(self._items)

    def __contains__(self, item_id):
        return item_id in self._items

    def get(self, item_id):
        return self._items[item_id]

    def items(self):
        return list(self._items.values())

    def add(self, item):
        if item.id in self._items:
            raise ValueError("duplicate item id: " + item.id)
        self._items[item.id] = item
        for term in set(tokenize(item.title)):
            self._postings.setdefault(term, set()).add(item.id)

    def remove(self, item_id):
        if item_id not in self._items:
            raise KeyError(item_id)
        del self._items[item_id]

    def update(self, item):
        if item.id not in self._items:
            raise KeyError(item.id)
        self._items[item.id] = item

    def vocabulary(self):
        return set(self._postings)

    def field_tokens(self, item_id):
        item = self._items[item_id]
        return {"title": Counter(tokenize(item.title))}

    def candidate_ids(self, terms):
        found = set()
        for term in terms:
            found.update(self._postings.get(term, set()))
        return {item_id for item_id in found if item_id in self._items}
