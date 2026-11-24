# dpll.py

A small SAT solver: DPLL with unit propagation and pure-literal elimination.
It reads DIMACS CNF and answers in the format SAT competitions use. Pure
stdlib.

## Why

SAT is the problem a lot of other problems turn into: scheduling, puzzles,
dependency resolution. DPLL is the smallest algorithm that solves it in any
useful sense, and it is short enough to see exactly where the work goes.
Having a brute-force checker next to it makes it a good one to test properly.

## API

```python
from dpll import parse_dimacs, solve, check

num_vars, clauses = parse_dimacs("p cnf 3 3\n1 -2 0\n2 3 0\n-1 -3 0\n")
model = solve(num_vars, clauses)     # {1: True, 2: True, 3: False}, or None
check(clauses, model)                # True
```

A literal is a variable number or its negation; a clause is a list of
literals; the formula is the list of clauses. `solve` returns a model for
every variable `1..num_vars` (unconstrained ones are `False`), or `None` if the
formula is unsatisfiable. It does not modify its input. `parse_dimacs` raises
`DimacsError` for malformed input.

## CLI usage

```
dpll.py [FILE]
```

Reads DIMACS CNF from `FILE` or stdin. Comment lines start with `c`; a clause
may span lines and ends at `0`. The `p cnf V C` counts are checked.

## Real example

```
$ printf 'p cnf 3 3\n1 -2 0\n2 3 0\n-1 -3 0\n' | python scripts/dpll.py
s SATISFIABLE
v 1 2 -3 0

$ printf 'p cnf 1 2\n1 0\n-1 0\n' | python scripts/dpll.py
s UNSATISFIABLE
```

## Exit codes

Following the SAT-competition convention:

- `10` - satisfiable.
- `20` - unsatisfiable.
- `1` - bad input or unreadable file.
- `2` - usage error.

## Design notes

- **Unit propagation first.** A clause with one literal left forces it, so the
  solver sets it and simplifies, repeating until nothing is forced. Most of
  the pruning comes from here.
- **Pure literals.** A variable that only appears with one sign can be set to
  satisfy every clause it is in, so it can never hurt to do it.
- **Branching.** Pick the variable that occurs most among the *shortest*
  clauses and try both values; short clauses are the ones closest to forcing
  something. There is no clause learning, so hard instances (pigeonhole with
  more than a handful of pigeons) blow up. That is the honest limit of DPLL.
- **Immutable clauses.** Clauses are frozensets and every assignment builds a
  new list, so backtracking is just returning; there is no undo log to get
  wrong, at the cost of copying.
- **Edge cases.** Tautologies (`x or not x`) are dropped, duplicate literals
  collapse, and an empty clause makes the formula unsatisfiable straight away.
  A truncated file shows up as a header count mismatch rather than a wrong
  answer.

## Running the tests

```
python tests/test_dpll.py
```

26 tests: DIMACS parsing and 11 kinds of malformed input, propagation chains,
a formula that needs real branching, pigeonhole (4 into 3 is unsatisfiable),
N-queens encodings for sizes 2 to 6, 500 random small formulas compared with a
brute-force search over every assignment (with a check that both answers are
well represented, and that each returned model really satisfies the formula),
and the CLI exit codes.
