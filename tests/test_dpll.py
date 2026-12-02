import itertools
import os
import random
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import dpll  # noqa: E402
from dpll import DimacsError, check, format_result, parse_dimacs, solve  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "dpll.py")


def brute_force(num_vars, clauses):
    """Try every assignment: the reference answer, only usable for small formulas."""
    for bits in itertools.product([False, True], repeat=num_vars):
        model = {v + 1: bits[v] for v in range(num_vars)}
        if check(clauses, model):
            return True
    return False


def pigeonhole(pigeons, holes):
    """Each pigeon sits in some hole; no two share one. Unsatisfiable if pigeons > holes."""
    var = lambda p, h: p * holes + h + 1  # noqa: E731
    clauses = [[var(p, h) for h in range(holes)] for p in range(pigeons)]
    for h in range(holes):
        for p1 in range(pigeons):
            for p2 in range(p1 + 1, pigeons):
                clauses.append([-var(p1, h), -var(p2, h)])
    return pigeons * holes, clauses


def queens(n):
    var = lambda r, c: r * n + c + 1  # noqa: E731
    clauses = [[var(r, c) for c in range(n)] for r in range(n)]
    cells = [(r, c) for r in range(n) for c in range(n)]
    for (r1, c1), (r2, c2) in itertools.combinations(cells, 2):
        if r1 == r2 or c1 == c2 or abs(r1 - r2) == abs(c1 - c2):
            clauses.append([-var(r1, c1), -var(r2, c2)])
    return n * n, clauses


class ParseTests(unittest.TestCase):
    def test_basic(self):
        text = "c a comment\np cnf 3 2\n1 -2 0\n2 3 0\n"
        self.assertEqual(parse_dimacs(text), (3, [[1, -2], [2, 3]]))

    def test_clauses_can_span_lines_and_share_a_line(self):
        self.assertEqual(parse_dimacs("p cnf 3 3\n1 2\n-3 0 2 0\n3 0\n"), (3, [[1, 2, -3], [2], [3]]))

    def test_empty_clause_is_kept(self):
        self.assertEqual(parse_dimacs("p cnf 1 1\n0\n"), (1, [[]]))

    def test_percent_terminator(self):
        self.assertEqual(parse_dimacs("p cnf 1 1\n1 0\n%\n0\n"), (1, [[1]]))

    def test_errors(self):
        cases = {
            "": "no 'p cnf' line",
            "1 0\n": "clause before",
            "p cnf 2\n": "bad problem line",
            "p dnf 2 1\n1 0\n": "bad problem line",
            "p cnf a b\n": "bad problem line",
            "p cnf 1 1\np cnf 1 1\n1 0\n": "bad problem line",
            "p cnf 1 1\n2 0\n": "literal 2 is outside 1..1",
            "p cnf 1 1\nx 0\n": "'x' is not an integer",
            "p cnf 1 1\n1\n": "not terminated by 0",
            "p cnf 1 2\n1 0\n": "promises 2 clauses but there are 1",
            "p cnf 1 0\n1 0\n": "promises 0 clauses but there are 1",
        }
        for text, msg in cases.items():
            with self.assertRaisesRegex(DimacsError, msg, msg=repr(text)):
                parse_dimacs(text)


class SolveTests(unittest.TestCase):
    def test_no_clauses_is_satisfiable(self):
        self.assertEqual(solve(2, []), {1: False, 2: False})

    def test_empty_clause_is_unsatisfiable(self):
        self.assertIsNone(solve(1, [[]]))

    def test_unit_conflict(self):
        self.assertIsNone(solve(1, [[1], [-1]]))

    def test_unit_propagation_chain(self):
        # 1, 1->2, 2->3, 3->4 forces everything true without branching.
        model = solve(4, [[1], [-1, 2], [-2, 3], [-3, 4]])
        self.assertEqual(model, {1: True, 2: True, 3: True, 4: True})

    def test_tautologies_are_ignored(self):
        model = solve(2, [[1, -1], [2]])
        self.assertTrue(model[2])

    def test_duplicate_literals(self):
        self.assertEqual(solve(1, [[1, 1, 1]]), {1: True})

    def test_variables_that_never_appear_are_still_in_the_model(self):
        model = solve(5, [[1, 2]])
        self.assertEqual(sorted(model), [1, 2, 3, 4, 5])

    def test_the_model_satisfies_the_formula(self):
        clauses = [[1, -2], [2, 3], [-1, -3]]
        model = solve(3, clauses)
        self.assertTrue(check(clauses, model))

    def test_needs_real_branching(self):
        # Every clause has two literals, no units and no pure literals.
        clauses = [[1, 2], [-1, -2], [2, 3], [-2, -3], [1, 3], [-1, -3]]
        self.assertIsNone(solve(3, clauses))

    def test_pigeonhole(self):
        n, clauses = pigeonhole(4, 3)
        self.assertIsNone(solve(n, clauses))
        n, clauses = pigeonhole(3, 3)
        model = solve(n, clauses)
        self.assertTrue(check(clauses, model))

    def test_queens(self):
        for size, satisfiable in [(2, False), (3, False), (4, True), (6, True)]:
            n, clauses = queens(size)
            model = solve(n, clauses)
            self.assertEqual(model is not None, satisfiable, f"{size} queens")
            if model:
                self.assertEqual(sum(model.values()), size)
                self.assertTrue(check(clauses, model))

    def test_agrees_with_brute_force_on_random_formulas(self):
        rng = random.Random(20261124)
        sat = unsat = 0
        for _ in range(500):
            n = rng.randint(1, 9)
            m = rng.randint(1, 5 * n)
            clauses = []
            for _ in range(m):
                k = rng.randint(1, 3)
                clauses.append([rng.choice([-1, 1]) * rng.randint(1, n) for _ in range(k)])
            model = solve(n, clauses)
            want = brute_force(n, clauses)
            self.assertEqual(model is not None, want, f"{n} vars, {clauses}")
            if model is not None:
                sat += 1
                self.assertTrue(check(clauses, model), f"bad model for {clauses}")
            else:
                unsat += 1
        # The formulas straddle the threshold, so both answers are well covered.
        self.assertGreater(sat, 100)
        self.assertGreater(unsat, 100)

    def test_input_is_not_modified(self):
        clauses = [[1, -2], [2, 3]]
        before = [list(c) for c in clauses]
        solve(3, clauses)
        self.assertEqual(clauses, before)


class FormatTests(unittest.TestCase):
    def test_unsat(self):
        self.assertEqual(format_result(None), "s UNSATISFIABLE")

    def test_sat_line(self):
        self.assertEqual(format_result({1: True, 2: False}), "s SATISFIABLE\nv 1 -2 0")

    def test_long_models_wrap(self):
        out = format_result({v: v % 2 == 0 for v in range(1, 80)}).splitlines()
        self.assertEqual(out[0], "s SATISFIABLE")
        self.assertTrue(all(l.startswith("v ") and len(l) <= 76 for l in out[1:]))
        self.assertTrue(out[-1].endswith(" 0"))
        nums = [int(t) for l in out[1:] for t in l.split()[1:]]
        self.assertEqual(nums[-1], 0)
        self.assertEqual(len(nums), 80)


class CliTests(unittest.TestCase):
    def run_cli(self, text, *args):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=text, capture_output=True, text=True)
        return r.returncode, r.stdout.replace("\r\n", "\n"), r.stderr

    def test_satisfiable_exits_10(self):
        code, out, _ = self.run_cli("c hi\np cnf 3 3\n1 -2 0\n2 3 0\n-1 -3 0\n")
        self.assertEqual((code, out), (10, "s SATISFIABLE\nv 1 2 -3 0\n"))

    def test_unsatisfiable_exits_20(self):
        code, out, _ = self.run_cli("p cnf 1 2\n1 0\n-1 0\n")
        self.assertEqual((code, out), (20, "s UNSATISFIABLE\n"))

    def test_bad_input_exits_1(self):
        code, out, err = self.run_cli("p cnf 2 1\n1 2\n")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("not terminated by 0", err)

    def test_missing_file_exits_1(self):
        r = subprocess.run([sys.executable, "-I", SCRIPT, "no-such.cnf"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stderr.startswith("dpll: "))

    def test_unknown_option_exits_2(self):
        self.assertEqual(self.run_cli("", "--nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
