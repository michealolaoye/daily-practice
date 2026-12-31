# Devlog

Notes on what I actually worked on, in the order I did it. New entries go on top.

## 2026-12-31

Added `scripts/mincostflow.py` - cheapest maximum flow, with prices that prove it.

Things I want to remember:

- The backward edge carries the negated cost, so undoing a unit refunds it. That
  is the whole reason greedy shortest paths end up optimal.
- One test expected `ValueError` for source equal to sink and got one from
  `min()` on an empty path. Checking only the exception type hid that.
- A test where the second unit has to give back an arc is the one worth writing
  by hand. Random networks cover the rest.

## 2026-12-30

Added `scripts/blossom.py` - maximum matching in general graphs, with a
Tutte-Berge certificate.

Things I want to remember:

- An odd cycle is the only thing that separates this from bipartite matching.
  Shrinking it is just relabelling every vertex in it with the same base.
- The certificate is worth having: graphs too big for brute force can still be
  checked, by code that shares nothing with the search.
- Seven mutants survived and none of them can change an answer. The nicest one:
  counting the barrier one too large is rounded away by parity.
- Every graph on up to six vertices is cheap to enumerate and worth doing first.

## 2026-12-28

Added `scripts/blake2.py` - BLAKE2b and BLAKE2s with key, salt, personalization
and any digest length, checked against `hashlib`.

Things I want to remember:

- The whole thing is the parameter block: key length and digest length go into
  word 0, salt into words 4-5, personalization into 6-7. Testing every key length
  and every salt/person split is what makes that trustworthy.
- A keyed hash of an empty message still compresses one block (the padded key),
  and the final block, even a full one, has to be held back for the last flag.
- 24 of 26 mutants caught; the survivors only matter beyond 2^64 bytes or are a
  harmless missing copy.
- One test failure was Windows: the CLI printed `\r\n`, so the test now
  normalises line endings.

## 2026-12-26

Added `scripts/scrypt.py` - scrypt with the Salsa20/8 core, BlockMix and ROMix
written out, checked against `hashlib.scrypt`.

Things I want to remember:

- The whole function is two loops over a table: fill it, then read it in an order
  taken from the data. Everything else is Salsa20/8 and the BlockMix shuffle.
- Two of my tests were wrong, not the code: I typed the salt hex for "solt", and
  `hashlib` raises `TypeError` for a negative `n`, not `ValueError`.
- Password lengths of 64, 65 and 130 bytes matter: PBKDF2-HMAC hashes any key
  longer than the 64 byte block first.
- It takes about a second for N = 1024 and r = 8. That is the point of the function,
  and also why this is a study and not a tool.
- Three mutations survive. They cannot change an answer, and the doc says why.

## 2026-12-23

Added `scripts/datecalc.py` - calendar arithmetic from the formulas, checked
against `datetime`.

Things I want to remember:

- Starting the year in March puts the leap day at the end, and that one idea
  removes every special case from the day-count formulas.
- Two of my own tests were wrong. One looped forever by stepping a date before
  year 1; the other expected January 31 to February 28 to be 28 days, when under
  my own rule for `diff` it is one month.
- Checking every day of the first two 400-year cycles plus the days around every
  month start up to 9999 is about 400,000 dates and runs in 25 seconds. Checking
  all 3.6 million took over ten minutes, so I dropped it.
- The one mutation that survives (December 28 against December 31 for the week
  count) cannot change an answer: 53-week years end on a Thursday or Friday.

## 2026-12-22

Added `scripts/fmindex.py` - an FM-index: count, locate and extract from the
Burrows-Wheeler transform and sampled tables.

Things I want to remember:

- The transform is one line once the suffix array exists, and backward search is
  two table lookups per byte of the pattern. Locating is the same step repeated
  until it hits a kept position.
- Extracting a slice needed a different anchor: start at the first kept offset
  at or after the end of the slice. Rounding down instead failed immediately.
- My first CLI test was wrong, not the code: an accented letter is two bytes, so
  the offsets move. Offsets are byte offsets and the doc says so.
- Checking all patterns up to length 5 on many small texts, at every sampling,
  caught everything I broke. The three changes that survive cannot change an
  answer.

## 2026-12-21

Added `scripts/reedsolomon.py` - Reed-Solomon encoding and decoding over GF(256),
with errors and erasures.

Things I want to remember:

- A tiny code is a great oracle: with 2 byte messages I can list every codeword
  and demand that the decoder agrees with a plain search.
- Too much damage does not always raise. It can produce a different valid
  codeword, and no decoder can tell. The docs say so.
- Mutation testing showed that no test needed the "found as many positions as
  errors" check. A random search found a word where it does: without it the
  decoder divides by zero.
- Three other guards seem never to fire. I kept them and wrote down that they are
  redundant.

## 2026-12-19

Added `scripts/merkle.py` - RFC 6962 Merkle trees with inclusion and consistency
proofs and their verifiers.

Things I want to remember:

- My "every wrong size is rejected" test was wrong, and the test failing taught me
  something: the root does not commit to the tree size, so a proof for a
  3 leaf tree also verifies as a 4 leaf proof. The size has to come from a signed
  tree head. I wrote that down as its own test.
- The CLI printed the size and root before it noticed the index was out of range.
  It now builds the proof first.
- My reference for the root reused `node_hash`, so a mutation that removed the
  `0x01` prefix passed. A test that writes the hashes by hand with `hashlib` fixed
  that. The two known values I typed from memory were right.
- Checking all proofs for all sizes up to 40, and every single damage to each, is
  cheap and finds more than a hand-picked set.

## 2026-12-17

Added `scripts/lca.py` - lowest common ancestors by binary lifting and by Euler
tour plus sparse table, with k-th ancestor and distance.

Things I want to remember:

- Two different algorithms in one class is good for testing: each is compared
  with the brute-force chain walk, and so they cross-check each other.
- I wrote an edge-count check for repeated edges, then a mutation that deleted
  it changed nothing. Tracing the search showed a repeated edge is always seen
  from the parent's side, so the check was unreachable and I removed it.
- Building the structures for 200,000 nodes takes about 5 s because the lifting
  table is a dict per level. Queries are fast; the build is not.

## 2026-12-16

Added `scripts/tarjan.py` - strongly connected components, bridges and cut
vertices. The references are the plain definitions, by brute force.

Things I want to remember:

- "Ignore the parent" is wrong once two edges join the same pair. Ignoring the
  particular edge I arrived by is right.
- One CLI test failed on the first run because my expected output was wrong: an
  isolated node is loaded first, so it is printed first. The order was still
  a valid reverse topological one.
- Writing the search with a stack of iterators keeps it close to the recursive
  version and survives a 50,000 node chain.

## 2026-12-15

Added `scripts/hungarian.py` - minimum or maximum cost assignment, exact
arithmetic, checked against trying every assignment.

Things I want to remember:

- Two properties I could test without a second solver: adding a constant to one
  row moves the answer by that constant, and in an optimal matching no swap of
  two rows can do better.
- Using `None` for "not reached yet" instead of infinity means `Fraction`s and
  50-digit integers go through the same code path as small ints.
- Every mutation I tried (not updating `u`, not updating visited nodes, ignoring
  `maximize`) was caught. I did not try a mutation on the path-flipping loop.

## 2026-12-14

Added `scripts/maxflow.py` - maximum flow and minimum cut with Dinic's
algorithm. The reference is brute force over every cut.

Things I want to remember:

- Max-flow min-cut makes testing easy at any size. A legal flow and a cut with
  the same total prove each other, so large random graphs need no second solver.
- The reverse edges are the whole trick. Without updating them, 8 tests fail.
- A recursive path search would hit Python's recursion limit on a long chain,
  so the search keeps its own list of edges and pops on a dead end.
- Forgetting to advance the pointer after a dead end does not give a wrong
  answer, it gives no answer: the suite just hangs.

## 2026-12-08

Added `scripts/simplex.py` - the two-phase simplex method for linear programs,
in exact `Fraction` arithmetic, with a small text format for the CLI. The
references are vertex enumeration and strong duality.

Things I want to remember:

- Exact arithmetic removes the tolerance question completely. A reduced cost is
  negative or it is not, and answers like `34/5` come out as themselves.
- Bland's rule (lowest index enters, lowest index leaves on ties) cannot cycle.
  I checked the other direction as a mutation: with the "most negative cost"
  rule, Beale's example never finishes. That shows up as a hang, not a failure,
  so it is a mutation check I ran by hand rather than something the suite can
  report.
- I also removed just the leaving-variable tie-break and *nothing failed*. So
  that half of Bland's rule is not covered by any test I wrote; the example that
  needs it (if there is one in my random problems) did not turn up. Worth saying
  out loud rather than claiming the rule is fully pinned down.
- Phase 1 leaves artificial variables in the basis at value zero when equalities
  are redundant. Pivoting them out, or deleting the row if there is no column to
  pivot on, handles duplicate equalities. The balanced transportation problem is
  exactly this case.
- Strong duality was the nicest test: solve the primal and, separately, the dual
  built from the transposed matrix; the values must match, or primal unbounded
  must pair with dual infeasible. It uses no vertex enumeration at all, so it
  disagrees with the code in different ways than the brute force would.
- My own mistake: the first draft of the diet-problem test said the optimum was
  28/5. The solver said 34/5; 2 * 8/5 + 3 * 6/5 is 34/5. The test was wrong.

## 2026-12-07

Added `scripts/myers.py` - bit-parallel edit distance and approximate substring
search (Myers 1999, Hyyro's version). A column of the dynamic-programming table
lives in two Python integers, so a whole column moves forward in a handful of
operations. The plain table is the reference for everything.

Things I want to remember:

- The whole trick is one line: `(((Eq & Pv) + Pv) ^ Pv) | Eq`. The carry of a
  big addition ripples along a run of cells the way a diagonal run of matches
  would in the table. Python's unbounded integers mean there is no block
  handling for patterns longer than 64.
- Edit distance and substring search differ by one bit: for the distance the top
  row is 0, 1, 2, ..., so a 1 is shifted in; for search the top row is zeros.
  Delete that `| 1` and six tests fail, which is a nice confirmation that the
  tests notice.
- Everything must be masked to the pattern length, because `~x` in Python is a
  negative number, not a 64-bit complement.
- Search reports end positions, not starts. A real hit lights up several
  neighbouring ends (an insertion or deletion at the edge still scores within
  k), so the test for planted copies allows a few positions of slack.
- My first large-text test was vacuous: random text almost never contains the
  pattern within 3 edits, so the loop over hits ran zero times and passed. I
  plant edited copies now and assert each is found.
- The CLI test caught a real bug: input is decoded as UTF-8 but output went
  through the console code page, so `cafe` with an accent came out as cp1252
  bytes. Same family as the stdin bug from the suffix array.
- Speed: two 20,000-symbol strings with 400 differences in 0.4 s. The table it
  replaces would be 400 million cells.

## 2026-12-06

Added `scripts/numtheory.py` - Miller-Rabin, Pollard's rho (Brent), extended
gcd, modular inverse, CRT for non-coprime moduli, totient, divisors, the Jacobi
symbol and Tonelli-Shanks square roots. All checked against brute-force
definitions on small inputs and against awkward big ones.

Things I want to remember:

- Miller-Rabin with the first 13 primes as bases is proven for n < 3.3e24. Above
  that I add 12 more bases, which is "no known counterexample", not a proof, and
  the docs say so. Shrinking the bases to 2, 3, 5, 7 makes the strong
  pseudoprime test fail (3215031751 is the one that gets through).
- The first draft of the hard-semiprime test hung for ten minutes, and the bug
  was in my test: I had put in two 67-bit primes, which needs about 10^10 rho
  steps. Rho costs about the square root of the smallest factor, so the test
  now uses two 40-bit primes (a million steps).
- I wrote in the docs that rho "keeps returning n" on prime squares, so I
  special-cased perfect squares. Then I tried rho on p^2 directly and it works
  fine. The special case stays because it is cheap, but the claim was a guess
  I had not checked, so I rewrote that paragraph.
- Brent's version takes one gcd per batch of 128 steps. If the batch overshoots
  and the gcd is n, replay it one step at a time.
- `crt` with non-coprime moduli is the part that is easy to get wrong: combine
  one congruence at a time and require gcd(m, n) to divide the residue
  difference.
- Tonelli-Shanks is only needed for p = 1 mod 4; 998244353 = 119 * 2^23 + 1 is
  the slow case, so it is tested explicitly. Every residue of 17 primes checked.

## 2026-12-04

Added `scripts/fracmatrix.py` - exact linear algebra on matrices of `Fraction`s:
RREF, rank, determinant, inverse, solving systems (with free variables) and null
spaces. The point is that "is the pivot zero?" has a real answer, no tolerance.

Things I want to remember:

- One Gauss-Jordan routine does the work for rank, inverse, solve and null
  space. Inconsistency is just a pivot landing in the `b` column.
- The determinant is its own forward-elimination loop that tracks the sign of
  each row swap. I broke that sign on purpose and five tests failed, so the
  checks (Leibniz sum, Cramer's rule, det(AB) = det(A)det(B)) do bite.
- Rank is checked against the largest non-zero minor, using entries in
  -1..1 so rank-deficient matrices come up often instead of almost never.
- Floats are rejected rather than converted. `Fraction(0.1)` is a 55-digit
  fraction, and a matrix quietly built from that is worse than an error.
  Strings like "0.1" are fine because they convert exactly.
- The 8x8 Hilbert matrix is a nice sanity check: its inverse is all integers,
  with n^2 in the corner, and exact arithmetic reproduces that.
- Nothing failed on the first run apart from a leftover no-op assertion I
  deleted, so the mutation check was the real evidence that the tests work.

## 2026-12-03

Added `scripts/kdtree.py` - a k-d tree with nearest, k-nearest, radius and box
queries, plus `insert` and a small CLI. Everything is compared with a plain
linear scan on random points.

Decisions I want to remember:

- The tie rule is the thing to get right. After sorting I move the split point
  left past equal values, so the left subtree is strictly smaller and the right
  is greater-or-equal; insert and the box search use the same rule. The tests
  use a tiny coordinate range on purpose so duplicates and ties are everywhere.
- The far side of a split is only worth visiting if the plane is closer than the
  current k-th best. I push it with a bound of the squared plane distance and
  skip it when the bound already exceeds the worst kept. It is the loose bound
  (just the plane), which is always safe.
- Queries and height() use an explicit stack. A tree built by inserting sorted
  points is a long chain, and recursion would hit Python's limit; there is a
  400-point test for exactly that.
- Ties at the k-th distance aren't broken in any defined way, so the test
  compares distances exactly and points only where they can't tie. The docs say
  so rather than promising an order I don't guarantee.
- Everything passed first time, which made me suspicious. I broke the pruning
  bound on purpose (multiplied it by 4) and six tests failed, so the comparison
  against the scan really does check the pruning.
- CLI quirk: a query like `-1,2` looks like an option to argparse, so negative
  coordinates need `--` first. It is tested and written in the docs.

## 2026-12-02

Added `scripts/ahocorasick.py` - Aho-Corasick multi-pattern search: build an
automaton from the patterns once, then scan a text in a single pass. It also
has a leftmost-longest "replace all" built on the same scan, and a small CLI.

Decisions I want to remember:

- Failure links are built breadth first. A node's failure target is always
  shallower than the node, so by the time I need it, it is already finished.
- The part that is easy to get wrong is output. Every pattern that is a suffix
  of the current node's string also matches, but walking all failure links to
  find them is slow. Each node stores a "dictionary link" to the nearest suffix
  node that ends a pattern, so the scan only visits real matches.
- Matches at the same end come out longest first without any sorting, because
  the node reached ends the longest one and each dictionary link is shorter.
- Replacement: sort matches by (start, -length), keep each one that starts at
  or after the previous end. A naive "try every pattern at every position"
  version is in the tests and gives the same answer on 500 random cases.
- Empty patterns are rejected with ValueError. They would match at every
  position, and I'd rather fail loudly than return n+1 meaningless matches.
- The CLI reads UTF-8 with no newline translation, the same rule as
  suffixarray.py, so offsets mean the same thing on every platform.
- It passed on the first run, so I checked the claim that matters, that
  nothing is reported twice and nothing is missed, with the random comparison
  against `str.find` rather than only the textbook example.

## 2026-11-30

Added `scripts/suffixarray.py` - a suffix array with an LCP array, and on top
of them substring search, longest repeated substring, a distinct-substring
count and the longest common substring of two texts. Every answer is checked
against the obvious quadratic version.

Decisions I want to remember:

- Prefix doubling: re-rank suffixes by (rank of first k, rank of next k) and
  double k until all ranks differ. A suffix that has run out gets key -1 so
  shorter suffixes sort first. All-equal text is the worst case and has its
  own test.
- Kasai's LCP walks suffixes in text order because the shared length can only
  drop by one from one suffix to the next. That is the whole reason it is
  linear.
- Search is two binary searches comparing only the first len(pattern)
  characters. My first version tried to do the upper bound in one clever
  bisect call; I replaced it with two plain searches before testing, because I
  could not explain it.
- distinct substrings = n(n+1)/2 - sum(lcp). Easy to forget, easy to test.
- For the common substring I join the texts with the integer -1, not a
  character, so no input can contain the separator. A test uses NUL in the
  text to prove it, and another checks a match can't straddle the join.
- Real bug from the tests: the CLI read stdin with the locale encoding (cp1252
  on this machine) but files as UTF-8, so bad UTF-8 on stdin was silently
  accepted and offsets differed by platform. Both now read UTF-8 with no
  newline translation.

## 2026-11-27

Added `scripts/fenwick.py` - Fenwick (binary indexed) trees: point updates and
prefix or range sums in O(log n), a `lower_bound` search, and a `RangeFenwick`
that handles range adds and range sums together. A small script CLI sits on
top for poking at it.

Decisions I want to remember:

- Slot `i` holds the sum of the `i & -i` values ending there. Queries clear the
  lowest set bit, updates add it. Everything else follows from that.
- The build is linear: each node pushes its total to its parent once. A test
  checks the tree is identical to one built with n adds, for sizes around the
  powers of two.
- `lower_bound` walks down the tree with power-of-two steps rather than
  binary-searching over prefix queries. Checked against a linear scan for every
  target, with zeros in the data, since zeros are where "first index" gets
  ambiguous.
- Range updates keep two trees, one over differences and one over `i * d[i]`.
  A range add ending at the last element has no "one past the end" slot, so
  that second point update is skipped; a test covers it.
- Negative indices raise rather than wrapping like Python lists. `prefix(-1)`
  is the one allowed exception and means the empty prefix.
- I got a CLI test expectation wrong (11 is first reached at index 2, not 3);
  the code was right.

## 2026-11-26

Added `scripts/sha256.py` - SHA-256 and HMAC-SHA-256 written out from FIPS
180-4 and RFC 2104, with a hashlib-shaped object (`update`, `digest`, `copy`)
and a `sha256sum`-style CLI. Slow on purpose to read; `hashlib` is the
reference it is tested against.

Decisions I want to remember:

- Padding is a `0x80` byte, zeros up to 56 mod 64, then the length in bits as
  8 bytes. A tail of 56 to 63 bytes has no room for the length and spills into
  a second block; the tests walk every length from 0 to 199 for that.
- Python integers don't wrap, so every addition is masked to 32 bits, and `~e`
  has to be masked too because it is negative.
- `update` buffers partial blocks and `digest` pads a copy of the tail, so
  asking for a digest mid-stream doesn't disturb the hash. A test calls it
  twice and keeps updating.
- Refuse `str` rather than guess an encoding; a silently wrong encoding is how
  hashes stop matching across machines.
- The CLI reads files in binary, in chunks, so CRLF content is untouched and a
  big file never has to fit in memory. A test hashes CRLF bytes to pin it.
- It passed every vector on the first run, which is why I added the random
  split-update test: it is the part a fixed vector doesn't exercise.

## 2026-11-25

Added `scripts/bktree.py` - a BK-tree for fuzzy word lookup, with a radius
search, a k-nearest search and a small CLI. A linear scan with an edit distance
per word is fine until the list gets long; this makes the same question cheap.

Decisions I want to remember:

- The pruning is the triangle inequality and nothing else: if the query is at
  distance D from a node, matches within r sit under children stored at
  distances D-r to D+r.
- `nearest` shrinks its radius as it finds candidates. The bound has to be
  inclusive, or words tying with the current worst get skipped and the
  tie-break by word comes out wrong. The random test with ties is what checks
  this.
- Plain Levenshtein, deliberately. The easy transposition variant (optimal
  string alignment) isn't a true metric, and a BK-tree silently loses matches
  if its metric breaks the triangle inequality.
- A test counts distance calls through a swapped-in function to show it really
  skips work (under half the list), not just returns the right answers.
- One test failure was mine: I had the order of `books` and `boon` backwards.
  `k` sorts before `n`.

## 2026-11-24

Added `scripts/dpll.py` - a SAT solver (DPLL with unit propagation and pure
literals) that reads DIMACS CNF and answers the way SAT competitions do, with
exit codes 10 and 20. A lot of other problems turn into SAT, and DPLL is the
smallest version of it that is still worth running.

Decisions I want to remember:

- Unit propagation does most of the work. Keep simplifying until nothing is
  forced, and only then branch.
- Clauses are frozensets and every assignment builds a new list. Backtracking
  is then just returning, with no undo log to get wrong.
- Branch on the variable most common in the shortest clauses; those are the
  ones nearest to forcing something.
- The random test caught a real bug I had not thought of: a formula holding an
  empty clause crashed the branching step on an empty score table. Empty
  clause now means unsatisfiable up front.
- No clause learning, so pigeonhole stops being cheap after about five
  pigeons. Fine for puzzles, which is what it is for.

## 2026-11-23

Added `scripts/astar.py` - shortest paths on a text map with A*, weighted
cells, optional diagonals, and the path drawn back onto the map. I wanted a
small version I could check against a plain Dijkstra.

Decisions I want to remember:

- The heuristic only has to never overestimate. Manhattan works for four-way
  moves and Chebyshev for eight-way, as long as every cell costs at least 1.
- `heapq` has no decrease-key, so a cheaper route pushes a second entry and
  the stale one is skipped when popped.
- Break ties towards the larger cost so far; otherwise A* fans out across a
  flat grid looking at cells that are no better.
- A diagonal move must have both orthogonal neighbours open. Without that rule
  a path slips between two walls that only touch at a corner.
- The random test runs 300 maps both ways against Dijkstra and also walks each
  returned path to check the cost adds up, so it checks the path and not just
  the number.

## 2026-11-20

Added `scripts/cronexpr.py` - parse a five-field cron expression and print its
next run times. I kept misreading cron lines, and writing the matcher made me
settle every quirk against what Vixie cron really does.

Decisions I want to remember:

- Search by jumping the coarsest wrong field (month, then day, hour, minute)
  instead of ticking minute by minute, so a leap-day schedule needs a few
  hundred steps instead of millions.
- If both day-of-month and day-of-week are restricted, a day matches when
  *either* does. `0 0 13 * fri` is every Friday plus every 13th, not Friday
  the 13th.
- Python's Monday=0 and cron's Sunday=0 don't line up, and `7` is an alias for
  Sunday. Fold 7 into 0 at parse time and cap `*/n` on weekdays at 6, or
  `*/2` picks up Sunday twice.
- `int()` accepts fullwidth digits, so check `isascii()` first; a test feeds it
  `１` to keep that honest.
- The random test compares 60 expressions against a slow minute-by-minute check
  and is why the suite takes about ten seconds.

## 2026-11-19

Added `scripts/udiff.py` - a unified diff generator using Myers' O(ND)
algorithm, the missing half of `applypatch.py`. `difflib` would do the job, but
I wanted to see how a shortest edit script is found and to produce exactly what
`patch` and `git apply` accept.

Decisions I want to remember:

- The search is a walk over diagonals, one more edit per round, keeping the
  furthest point on each; the first path to the corner is a shortest one. Every
  round is saved to walk back, so memory is O(D squared); past 4000 edits it
  gives up and replaces the whole file, which is still a valid patch.
- Strip the common prefix and suffix first. Real edits are small, so D is.
- Two changes share a hunk when the gap between them is at most twice the
  context. Empty ranges name the line *before* the gap (`-0,0` for an insert
  at the top) and one-line ranges drop the `,1`.
- Lines compare exactly, line ending included: `b` vs `b` + newline is a
  delete and an insert, which is where the end-of-file marker comes from.
- Decode with `surrogateescape` so a stray Latin-1 byte comes out unchanged.

The proof is in the tests: the script rebuilds `b`, is minimal against an LCS
table on 400 random pairs, 300 random patches (ragged ends, context 0 to 8)
apply and reverse through `applypatch.py`, more through `git apply`, and six
simple cases match `git diff --no-index` hunk for hunk.

Things that bit me, all in my harness and tests and not the diff: on this
machine `git apply` rewrites files with CRLF unless you pass `-c
core.autocrlf=false`, which made 285 of 300 correct patches look wrong; git
appends the nearest function line after the second `@@` (diff -u doesn't);
and I had counted hunk headers wrongly in two tests. The full suite took 27
seconds because of all the `git` subprocesses, so it is down to about 15.

Mutations: I broke it eleven ways. Nine failed tests: the hunk merge
boundary, the one-line range rule, the empty-range rule, the end-of-file
marker, the binary check, decoding with `replace`, the edit cap, the start of
a pure-insertion hunk (only the slow tests that run real patch tools caught
that one, a good argument for having them) and the tie-break in the search
(that only changes which shortest script is chosen, and one test compares
hunks with git's). The other two are equivalent: dropping the prefix strip
changes speed only, and so does taking the start of a hunk from its first
op instead of its first non-insert.

## 2026-11-18

Added `scripts/base58.py` - Base58 and Base58Check, the encoding Bitcoin
addresses are written in. It's an old idea (a big number in a friendlier
alphabet) and I wanted the details: what happens to leading zeros and why a
checksum is needed.

Things I want to remember:

- The bytes are one big integer, so leading zero bytes vanish unless they
  are written separately: each becomes a `1`, the alphabet's zero digit.
  `\0\0a` is `112g`.
- Base58Check is the payload plus 4 bytes of double SHA-256. It catches any
  single mistyped character (the test tries every character at every
  position of the genesis address); random corruption still gets through
  about once in 4 billion.
- The alphabet drops `0 O I l`. The Flickr alphabet has the same 58
  characters with lower case first, so the same text decodes to different bytes.
- Input is capped at 64 KiB. The conversion is quadratic and I'd rather
  refuse than hang.
- Checksum errors don't repeat the text, since it may be a private key.

I hand-wrote my expectation that Flickr encodes `a` as `2G`; it's `2F`, because
Flickr leaves out `l` too so upper case starts one place earlier. The code was
right and my arithmetic was wrong. The Bitcoin Core vectors, the genesis address
(`1A1zP1...`) and a WIF private key all passed first time. I broke the script
nine ways (no leading ones, no leading zeros on decode, checksum not checked,
3-byte checksum, single hash, short-input check, spaces accepted, no size cap);
each failed 1 to 10 tests.

## 2026-11-17

Added `scripts/bencode.py` - the encoding inside `.torrent` files, with a
decoder that only accepts what an encoder would write, and a command that
prints a torrent's info-hash. It's a tiny format that looks forgiving, and a
torrent's identity is a hash of its `info` bytes, so any second spelling of
a value is a different torrent.

Decisions I want to remember:

- Refuse `i03e`, `i-0e`, `01:a`, unsorted keys, duplicate keys and trailing
  bytes; errors name the byte offset.
- Keys sort as raw bytes (`B` before `a`), not as text.
- The info-hash is the SHA-1 of the original slice of the `info` value,
  not of a re-encoding, and the whole file still has to be valid.
- Depth is capped at 100 so `l` x 5000 is an error, not a `RecursionError`.
- `bytes.isdigit()` is ASCII-only, which is what I wanted; the `str`
  version would have accepted Arabic-Indic digits.
- Binary strings print as `{"hex": ...}`, never guessed as text.

Two of my own test fixtures failed on the first run, and that was the
decoder doing its job: I'd put `announce` after `info` and `comment` after
`info`, both out of order. I fixed the fixtures, not the decoder. I broke
the script eleven ways; nine were caught straight away, one was an
unreachable check (removed), and one (the "string claims more bytes than
there are" check) was only caught by accident through the trailing-bytes
check, so it got its own test. 29 tests pass. One existing
`test_applypatch` failure (unicode output through a pipe on this Windows
shell) fails the same without my changes; I haven't touched it today.

## 2026-11-13

Added `scripts/safeextract.py` - unpacks a tar or zip into a new directory,
all or nothing, and refuses archives that try to write anywhere else.
Deploys unpack archives constantly, and `extractall` trusts them: `../`
names, a symlink to `/etc` followed by a file "inside" it, device files,
zip bombs.

Decisions I want to remember:

- Check every member first and report every problem, then write.
- Nothing may sit under a file or a symlink from the same archive, in
  either order. Refusing that is simpler and safer than resolving it.
- Symlink targets are walked step by step, and stepping *through* another
  link is refused: with `s -> .`, `x -> s/../y` looks like `y` but lands
  outside. Hard links become copies.
- Sizes are checked from the headers and again while copying, since zip
  headers can lie.
- Extract into a `.safeextract-*` sibling and rename at the end. DEST must
  not exist, so a failure never leaves half a tree and nothing gets
  overwritten.
- `aux.txt`, `a:b` and case-only clashes are refused too, because an
  archive that only extracts properly on one OS is a bug.

The first smoke run, before committing the script, flagged every entry of
a zip made by Python's `writestr` as a "special file". Those entries store
permission bits with no file type. Only an explicit non-regular type
counts now.

On the first test run 5 tests failed, all my own mistakes: `café` is 5
bytes, `a:b` really is a drive-relative path on Windows, `...` ends in a
dot and is meant to be refused, my mock skipped the check that fills in
paths, and `tarfile`'s `data` filter turns `/abs` into `abs` instead of
refusing it. That last one is now a test of its own. 28 tests pass; the
one that creates a real symlink skips here, since this Windows account
can't make symlinks. I broke the script six ways (no `..` check, no
"inside a non-directory" check, links through links, no byte counting, no
clean-up, case clashes allowed); each failed 1 to 3 tests. Without the `..`
check, `..` is still refused, because it ends in a dot.

## 2026-11-12

Added `scripts/changelog.py` - reads `git log` since the last tag and
prints release notes plus the next version from Conventional Commits. Every
release tag needs "what's the next version" and "what changed", and if
the commits follow the convention both answers are already there.

Decisions I want to remember:

- Breaking is major, `feat` minor, `fix`/`perf` patch, and the highest one
  wins. Before 1.0.0 a breaking change only bumps the minor version, which
  semver allows.
- `BREAKING CHANGE:` only counts in the last paragraph (the footer), in
  upper case. Otherwise a body that just talks about a breaking change
  would cut a major release.
- Commits that aren't Conventional Commits are named on stderr, not
  dropped silently; `--strict` makes them fail the run.
- Merges are skipped, the tag's `v` prefix is kept, and a tag that isn't
  `X.Y.Z` stops the run instead of guessing.
- git gets an argument list, and a `--since` starting with `-` is refused.
  `--since=--output=x` would otherwise reach git as an option.
- Exit 1 for "nothing to release", so a pipeline can do
  `if v=$(changelog.py --next); then git tag "$v"; fi`.

All 34 tests passed first time (most of them build real throwaway git
repos), so I broke the script five ways (footers anywhere in the body,
merges not skipped, no pre-1.0 rule, newest first, option-like `--since`
allowed). Each failed 1 or 2 tests.

## 2026-11-11

Added `scripts/uritemplate.py` - expands RFC 6570 URI templates
(`/repos/{owner}/{repo}/issues{/number}{?state}`). Deploy scripts and API
clients build URLs all day, and f-strings are how `?q=a b` or
`/issues/None` ends up in a request.

Decisions I want to remember:

- One table drives all eight operators, as in the RFC's Appendix A.
  `{?x}` gives `?x=` for an empty string and `{;x}` gives `;x`; the only
  difference is one cell in that table.
- `{+x}` and `{#x}` keep reserved characters and existing `%XX` triplets,
  but a lone `%` is still `%25`.
- Prefixes count characters, not bytes, and in `{+x:N}` a triplet counts as
  one character so it's never cut in half. A prefix on a list is an error
  rather than something to quietly ignore.
- `None`, `[]` and `{}` are undefined and disappear with their prefix;
  `""` is defined. Booleans are refused because every API spells them
  differently.
- Malformed templates raise with a position instead of returning half a URL.

Testing: the main test runs every example in RFC 6570 sections 3.2.1 to
3.2.9. My first copy of the tables was short by four rows (the
`O{empty}X` ones). The row-count assert failed, though only because I'd
guessed the count wrong too. Extracting the rows from the RFC text and
diffing them against the test showed what was missing, and the copy now
matches row for row. The script passed all of them. I broke it five ways (wrong
`ifemp` for `;`, prefixes splitting triplets, empty lists counting as
defined, unencoded dict keys, accepting future operators), and each made 1
to 5 tests fail.

## 2026-11-09

Added `scripts/ignorematch.py` - works out what a project's `.gitignore`
files ignore, without git. Backup scripts, packagers and watchers all need
to skip ignored files, and a quick `fnmatch` gets the rules wrong.

Decisions I want to remember:

- The rule people forget: nothing inside an ignored directory can be
  re-included. With `build/` ignored, `!build/keep.txt` does nothing, but
  `build/*` plus `!build/keep.txt` works. `why()` checks every parent
  directory before the path itself.
- A slash at the start or in the middle anchors a pattern to its
  `.gitignore`'s directory. A trailing slash alone doesn't anchor; it means
  "directories only".
- `**` is only special as a whole segment: zero or more directories in `**/x`
  and `a/**/b`, one or more in `a/**`. In `a**b` it's just `*`.
- Deeper `.gitignore` files are added after shallower ones, so they win;
  `.git/info/exclude` goes first, so it loses to everything.
- The real check is a test that builds a git repository and compares my
  answers with `git check-ignore` for 8 pattern sets over 30 paths. They
  agreed on the first run, and so did the other 56 tests, so I broke the
  script four ways (no parent check, `*` crossing `/`, no anchoring,
  ignoring the directory-only flag). Each failed 3 to 7 tests, and the git
  cross-check caught all four on its own.

## 2026-11-06

Added `scripts/applypatch.py` - applies a unified diff to a tree of files,
all or nothing. `patch` and `git apply` aren't always there, and I wanted
two guarantees together: nothing changes unless every hunk fits, and a diff
from elsewhere can't write outside the directory it's applied to.

What the tests caught on the first run (four things in the script):

- A `\ No newline at end of file` marker in the *middle* of a hunk (after
  the last `-` line, before the `+` lines) was rejected as garbage. I'd only
  handled it at the end of a hunk. Parsing now treats it as belonging to the
  line above wherever it appears.
- Path traversal got through with `-p1`: `+++ ../x` lost its `..` to the
  strip before I checked for it. The check now runs on the whole path first.
- The progress lines printed `new\dir\f.txt` on Windows. Paths are now
  joined with `/` internally.
- The offset reported for a later hunk was relative to the previous hunk, not
  to the diff. It's now measured against the diff, like GNU patch.

One more failure was a mistake in my own test (a wrong strip count).

Decisions I want to remember:

- Context must match exactly but position needn't: each hunk is tried at the
  stated line, then growing offsets either side, nearest wins, and no fuzz. A
  hunk whose context changed fails instead of landing somewhere doubtful.
- Final newlines are part of matching. A hunk that mentions a missing final
  newline only matches at the end of a file that really lacks one.
- Everything is worked out in memory before anything is written, so a failed
  hunk never leaves a half-patched tree. A full disk during the write phase
  is the one case I can't promise about.
- `-R` swaps the two sides of every hunk and the two paths, so reversing a
  creation deletes the file.
- A seeded random test pushes `difflib` diffs of random edits through both
  directions. I also broke the script three ways (no `..` check, ignoring
  the final-newline rule, no ordering floor) and each failed 2 to 4 tests.

## 2026-11-04

Added `scripts/mdtable.py` - tidies Markdown tables so the columns line up.
Add one longer cell and every other row in the source is out of line; the
rendered page looks fine but diffs are harder to read. It has a `--check`
mode for a pre-commit hook or CI, and `-i` to rewrite files.

Decisions I want to remember:

- What counts as a table is deliberately strict: a header, a delimiter row
  with the same number of cells, and at most three spaces of indent. Prose
  with a stray `|` is left alone, and a four-space indent (a code block) is
  not mistaken for a table. Fenced code and quoted tables are skipped.
- Widths are display widths, not `len()`. Japanese text counts 2 columns and
  combining accents count 0, otherwise `日本語` never lines up.
- `\|` is content, not a separator, and counts toward the cell's width.
- A row with more cells than the header is an error, not something to drop.
  Some renderers throw the extra cells away; I'd rather be told.
- A line with no pipe ends the table. Renderers disagree about that case,
  and ending the table is the cautious reading.
- In-place writes go through a temporary file and `os.replace`, so an
  interrupted run can't leave a half-written README, and a file that's
  already tidy isn't touched at all.
- Line endings are preserved (CRLF stays CRLF, no final newline stays none),
  which means reading and writing without newline translation.

All 67 tests passed on the first run, which made me suspicious, so I
broke the script on purpose twice (removed the fence check, then the
indent check) to confirm the matching tests fail. They did.

Added `tests/test_mdtable.py` (`unittest`, 67 tests, one POSIX-only skipped
on Windows) and `docs/mdtable.md`.

## 2026-11-03

Added `scripts/jsonl.py` - filter, pick fields from and count JSON Lines.
`grep 500` on a structured log matches a timestamp as happily as a status,
and what I actually want is "records where `status` is at least 500" or
"how many per path". `jq` does it but isn't installed on every machine I
use, and I only need three of its jobs.

Decisions I want to remember:

- A missing field is not `null`. `get_path` returns a marker, so
  `status=null` matches only a real null, and a missing field makes `!=`
  true and every ordering operator false.
- JSON equality, not Python equality. In Python `True == 1`; in JSON they
  are different, so `a=1` must not match `true`. Same for `200` against
  `"200"`.
- Ordering only compares two numbers or two strings. `"10" > 5` is false
  instead of an exception, so one odd record doesn't kill a long run.
- It streams, which means a bad line half way through is reported after the
  earlier records have been printed. `--skip-bad` is the escape hatch.

The tests caught a real bug: output containing `café` came back undecodable
because a Windows pipe uses the locale code page (cp1252), not UTF-8, and a
character outside that code page would have crashed the printer outright.
JSON Lines is UTF-8, so both streams are now forced to it, and there's a
test with Japanese text and an emoji so it can't quietly regress.

Also: a closed pipe (`| head`) is `EPIPE` on Unix but `EINVAL` on Windows,
and my first closed-pipe test deadlocked because it wrote all its input
before reading any output. Feeding the input from a file fixed it.

Added `tests/test_jsonl.py` (`unittest`, 69 tests) and `docs/jsonl.md`.

## 2026-11-02

Added `scripts/toposort.py` - orders things so each one comes after what it
depends on, either as a flat list or as levels that could run in parallel.
Build steps, migrations and start-up order all have this shape. What I
wanted was a useful error: "there's a cycle somewhere" is no help in a graph
of 200 items, `a -> b -> c -> a` is.

Decisions I want to remember:

- Finding the cycle is easy once you see why: when the sort gets stuck,
  every leftover item still depends on another leftover item. Follow any one
  dependency and you must eventually repeat an item, and that loop is a
  real cycle. Items that only lead into it, or hang off it, aren't reported.
- No recursion. It works level by level, so a chain of 5000 items is fine.
  There's a test for exactly that.
- Ties keep first-mention order so the output is stable, which matters when
  you diff build logs.
- A self-dependency (`x: x`) is a cycle, not something to skip.
- The CLI builds the whole answer before printing, so a cycle never leaves
  half an order on stdout for the next script to act on.

Added `tests/test_toposort.py` (`unittest`, 45 tests) and
`docs/toposort.md`.

## 2026-10-30

Added `scripts/waitfor.sh` - waits until a TCP port, an HTTP URL, a file or
a command is ready, then exits. It's the deploy-side tool I keep reaching
for: "don't run migrations until the database is up". `sleep 10` is the
usual answer and it's always either too short or too long, so this polls
and returns the moment the thing is ready, or exits 1 if it never is.

Choices:

- Arguments are never built into a command string. `cmd` runs `"$@"`
  directly and `tcp` passes host and port to a child `bash` as positional
  parameters, so a target with spaces or a `;` is just a strange name. I
  wrote a test with a filename containing `; touch ...` and checked the
  file never appears.
- Every probe has its own cap (2s for tcp, 3s for http), otherwise one hung
  connection can eat the entire timeout.
- For http, "ready" is 2xx or 3xx. A 404 or 503 is the normal state while a
  service starts, so it counts as not yet; `-s` covers the case where an
  odd status is the healthy answer.

The timeout uses whole seconds from `date +%s`, so it can be a second off.
That's fine here and it works in any bash, which I preferred to chasing
sub-second timing.

Also added a `.gitattributes` so `*.sh` files always keep LF line endings.
This machine converts to CRLF on checkout, and a CRLF shell script fails
with a confusing error.

Added `tests/test_waitfor.sh` (36 assertions; the tcp/http cases use a
throwaway `python -m http.server`) and `docs/waitfor.md`.

## 2026-10-29

Started this repo and added `scripts/ttlcache.py`, an in-memory cache where
entries expire after a time-to-live, with an optional size cap. I reach for
"remember this for a minute" more often than "remember the last N things",
and an LRU cache can't do the first one because it only evicts on size.

Decisions I want to remember:

- Expiry is lazy. No background thread; dead entries are dropped when
  something looks at them, plus a `purge()` for when memory matters.
- Reading an entry doesn't extend it, so it's a real TTL and not an idle
  timeout. Writing the key again restarts the clock.
- When the cache is full I drop expired entries before evicting any live
  one, so a live entry only goes if there's no dead weight to remove.
- The clock is a parameter, defaulting to `time.monotonic`. That made every
  expiry test exact and sleep-free, and it avoids wall-clock jumps.

Added `tests/test_ttlcache.py` (`unittest`, 29 tests) and `docs/ttlcache.md`.
