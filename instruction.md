# Search and Recommendation: Cross Module Evolution

## Scope boundary

Upgrade the baseline package under `app/reco/` so search, recommendation
and unified discovery behave as one system. Work only inside `app/`.
Do not read or depend on tests, solution patches, checkpoints or audit
artifacts. Use only the Python standard library. Keep every public API
signature that already exists in `app/reco/models.py` and
`app/reco/__init__.py`.

The baseline is intentionally naive. It matches exact title words only,
sorts by popularity, ignores profiles and filters, and returns nothing
for an empty discovery query. Your job is the evolution described below,
not a rewrite of the data model.

## M1. Text normalization and incremental index

1. Tokenization lowercases, splits on punctuation, drops common English
   stopwords, and lightly normalizes plurals and common verb forms so
   that, for example, a plural query term matches its singular form.
2. Synonym groups connect related vocabulary across modules. At minimum
   audio terms such as headphones and earbuds must find each other, and
   outdoor terms such as waterproof and rain gear vocabulary must be
   connected through shared tags or canonical terms.
3. `SearchIndex` supports add, remove and update. After a removal the
   item must not be findable. After an update the old vocabulary must
   stop matching and the new vocabulary must match. Adding a duplicate
   id raises `ValueError`. Removing or updating a missing id raises
   `KeyError`. A sequence of mutations must behave like a fresh index
   built from the final item set.

## M2. Field weighted search ranking

1. `rank_search` matches title, tags, category and description, in that
   order of strength. A title match must beat repeated description
   mentions. A tag match must beat a description mention.
2. An exact phrase in the title earns a bonus over the same words in a
   different order.
3. A query term of length four or more prefix matches indexed terms.
4. Popularity, quality and freshness are bounded tie breakers. They
   must never let a weak text match beat a strong title match.
5. Liked tags boost and disliked tags demote results when a profile is
   supplied. Disliked items still appear in search, only lower.
6. Hard filters apply before ranking: category set, maximum price in
   cents (inclusive), locale (a global item matches any locale),
   in stock only by default, and excluded ids.
7. Results are deterministic. Equal scores order by item id ascending.
   Scores are finite and non increasing. Each result carries human
   readable reason codes such as a matched field and term, a liked tag,
   or a popularity note. An empty or stopword only query returns an
   empty list from `rank_search`. A non positive limit raises
   `ValueError`.

## M3. Personalized recommendation and cold start

1. `recommend` excludes items already in the profile history, the seed
   item itself, and any item carrying a disliked tag.
2. Liked tags and similarity to history items (shared tags and shared
   category) must be able to beat raw popularity. Reasons must name the
   liked tag or the history item that caused the recommendation.
3. With no profile signals, cold start ordering follows popularity,
   quality and freshness.
4. A seed item id recommends similar items first and excludes itself.
5. The same hard filters as search apply.
6. Diversity reranking limits category and brand repetition when close
   alternatives exist. In a close field, the top four must not be all
   one category, and the top three must not be all one brand when other
   brands are nearly as strong.

## M4. Unified discovery pipeline

1. `discover` with a query returns only items that match the query,
   fused with personalization and diversity reranking. A liked but
   irrelevant item must not enter query results.
2. `discover` with an empty or stopword only query behaves as
   recommendation mode.
3. Pagination is stable: pages at increasing offsets do not overlap,
   their union is the head of the full ordering, `total` counts all
   filtered candidates rather than the page size, and `next_offset` is
   `None` exactly when no further page exists. A negative offset or a
   non positive limit raises `ValueError`.
4. A mistyped query term produces a corrected suggestion through
   `suggest_query` and on the returned page. A correctly spelled query
   produces no suggestion. A query with no matches returns an empty
   page with total zero.
5. Explanations survive the pipeline. Every returned result has at
   least one reason code.

## Non goals

No network calls, no third party packages, no real user data, no
persisted state, no web server, and no changes to the seed catalog
schema. Determinism is a feature: the same inputs must always produce
the same ordering on any machine.

## Running locally

    python3 -m app.reco.cli --query "waterproof trail"
    python3 -m unittest discover -s tests -v
