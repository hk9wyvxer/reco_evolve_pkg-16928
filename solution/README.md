# Solution artifacts

`reference.patch` is the oracle implementation. It evolves the five
baseline modules under `app/reco/` (text, index, ranker, recommender,
pipeline) and touches nothing else. `solve.sh` applies it to a clean
workspace and probes the CLI. It works with git, with GNU patch, or
with the bundled pure Python applier when neither tool exists in the
solve container.

`alt_impl.patch` is a second, independently structured implementation
of the same contract. It rebuilds the index on every mutation instead
of maintaining postings incrementally, scores with set overlap and a
damped popularity curve instead of linear field weights, recommends
from a tag centroid instead of per history bonuses, and suggests
corrections with difflib instead of edit distance. Both patches pass
the full behavior suite, which is the evidence that the tests grade
behavior rather than one implementation shape.

Apply either patch only to the unmodified baseline. Applying one on
top of the other is not supported and is not needed.
