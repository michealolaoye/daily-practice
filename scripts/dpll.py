#!/usr/bin/env python3
"""A small SAT solver: DPLL with unit propagation and pure-literal elimination.

Reads a formula in DIMACS CNF and prints `s SATISFIABLE` with a model, or
`s UNSATISFIABLE`, in the format SAT competitions use. Variables are positive
integers, a literal is the variable or its negation, a clause is a list of
literals, and a formula is satisfied when every clause has a true literal.

The search is the classic Davis-Putnam-Logemann-Loveland procedure: simplify
by unit propagation (a clause with one literal left forces it) and by pure
literals (a variable that only appears with one sign can be set to match),
then branch on the variable that appears most often in the shortest clauses.
No clause learning, so it is for puzzles and teaching, not for industrial
instances. Pure stdlib."""

import argparse
import sys


class DimacsError(ValueError):
    pass


def parse_dimacs(text):
    """Return (num_vars, clauses). Comments (`c ...`) and the `p cnf V C` line are
    handled; a clause may span lines and ends at 0. The declared counts are
    checked, since a mismatch usually means a truncated file."""
    num_vars = declared = None
    clauses = []
    current = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("c"):
            continue
        if line.startswith("%"):  # some benchmark files end with "%\n0"
            break
        if line.startswith("p"):
            parts = line.split()
            if num_vars is not None or len(parts) != 4 or parts[1] != "cnf":
                raise DimacsError(f"line {lineno}: bad problem line {line!r}")
            try:
                num_vars, declared = int(parts[2]), int(parts[3])
            except ValueError:
                raise DimacsError(f"line {lineno}: bad problem line {line!r}") from None
            if num_vars < 0 or declared < 0:
                raise DimacsError(f"line {lineno}: negative count in problem line")
            continue
        if num_vars is None:
            raise DimacsError(f"line {lineno}: clause before the 'p cnf' line")
        for tok in line.split():
            try:
                lit = int(tok)
            except ValueError:
                raise DimacsError(f"line {lineno}: {tok!r} is not an integer") from None
            if lit == 0:
                clauses.append(current)
                current = []
            elif abs(lit) > num_vars:
                raise DimacsError(f"line {lineno}: literal {lit} is outside 1..{num_vars}")
            else:
                current.append(lit)
    if num_vars is None:
        raise DimacsError("no 'p cnf' line")
    if current:
        raise DimacsError("the last clause is not terminated by 0")
    if len(clauses) != declared:
        raise DimacsError(f"the header promises {declared} clauses but there are {len(clauses)}")
    return num_vars, clauses


def solve(num_vars, clauses):
    """Return a model as {var: bool} covering every variable, or None."""
    work = []
    for c in clauses:
        lits = set(c)
        if not lits:
            return None  # an empty clause can never be satisfied
        if any(-l in lits for l in lits):
            continue  # a tautology is always true
        work.append(frozenset(lits))
    model = _dpll(work, {})
    if model is None:
        return None
    return {v: model.get(v, False) for v in range(1, num_vars + 1)}


def _assign(clauses, lit):
    """Make `lit` true: drop satisfied clauses, shorten the rest. None on conflict."""
    out = []
    for c in clauses:
        if lit in c:
            continue
        if -lit in c:
            c = c - {-lit}
            if not c:
                return None
        out.append(c)
    return out


def _dpll(clauses, model):
    model = dict(model)
    while True:
        if not clauses:
            return model
        unit = next((next(iter(c)) for c in clauses if len(c) == 1), None)
        if unit is None:
            lits = {l for c in clauses for l in c}
            pure = next((l for l in lits if -l not in lits), None)
            if pure is None:
                break
            unit = pure
        model[abs(unit)] = unit > 0
        clauses = _assign(clauses, unit)
        if clauses is None:
            return None
    # Branch on the variable with the most occurrences in the shortest clauses.
    shortest = min(len(c) for c in clauses)
    score = {}
    for c in clauses:
        if len(c) == shortest:
            for l in c:
                score[abs(l)] = score.get(abs(l), 0) + 1
    var = max(score, key=lambda v: (score[v], -v))
    for lit in (var, -var):
        reduced = _assign(clauses, lit)
        if reduced is None:
            continue
        found = _dpll(reduced, {**model, var: lit > 0})
        if found is not None:
            return found
    return None


def check(clauses, model):
    """True if `model` satisfies every clause."""
    return all(any(model[abs(l)] == (l > 0) for l in c) for c in clauses)


def format_result(model, width=76):
    if model is None:
        return "s UNSATISFIABLE"
    lits = [str(v if val else -v) for v, val in sorted(model.items())] + ["0"]
    lines = ["s SATISFIABLE"]
    cur = "v"
    for tok in lits:
        if len(cur) + 1 + len(tok) > width:
            lines.append(cur)
            cur = "v"
        cur += " " + tok
    lines.append(cur)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="dpll.py",
        description="Solve a DIMACS CNF formula with DPLL.",
        epilog="Exit codes follow SAT-competition convention: 10 satisfiable, 20 unsatisfiable; "
        "1 for bad input; 2 for a usage error.",
    )
    ap.add_argument("file", nargs="?", default="-", help="DIMACS file (default: stdin)")
    args = ap.parse_args(argv)
    try:
        if args.file == "-":
            text = sys.stdin.read()
        else:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
        num_vars, clauses = parse_dimacs(text)
    except (OSError, UnicodeDecodeError, DimacsError) as err:
        print(f"dpll: {err}", file=sys.stderr)
        return 1
    model = solve(num_vars, clauses)
    print(format_result(model))
    return 20 if model is None else 10


if __name__ == "__main__":
    sys.exit(main())
