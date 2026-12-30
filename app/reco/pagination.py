"""Page window arithmetic for discovery responses.

The pipeline owns ordering. This module owns the bookkeeping around
offsets so the HTTP layer and the pipeline agree on when a next page
exists and how large the candidate pool was.
"""

from dataclasses import dataclass

from .errors import require


@dataclass(frozen=True)
class PageWindow:
    offset: int
    limit: int
    total: int

    @property
    def end(self):
        return min(self.offset + self.limit, self.total)

    @property
    def next_offset(self):
        candidate = self.offset + self.limit
        return candidate if candidate < self.total else None

    @property
    def has_previous(self):
        return self.offset > 0

    @property
    def page_number(self):
        return (self.offset // self.limit) + 1 if self.limit else 1

    def meta(self):
        return {"offset": self.offset, "limit": self.limit,
                "total": self.total, "next_offset": self.next_offset,
                "page": self.page_number, "has_previous": self.has_previous}


def make_window(total, limit, offset):
    require(limit > 0, "limit must be positive")
    require(offset >= 0, "offset must not be negative")
    require(total >= 0, "total must not be negative")
    return PageWindow(offset=int(offset), limit=int(limit), total=int(total))


def slice_page(rows, limit, offset):
    window = make_window(len(rows), limit, offset)
    return list(rows[window.offset:window.end]), window


def page_count(total, limit):
    require(limit > 0, "limit must be positive")
    if total <= 0:
        return 0
    return (total + limit - 1) // limit


def offsets_for(total, limit):
    return [start for start in range(0, max(total, 0), limit)] if limit > 0 else []
