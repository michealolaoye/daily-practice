import itertools
import os
import random
import subprocess
import sys
import tempfile
import unittest
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "blossom.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from blossom import barrier, bound, maximum_matching, parse  # noqa: E402


def brute(n, edges):
    """Matching size by trying every choice for the lowest free vertex."""
    adj = [0] * n
    for u, v in edges:
        if u != v:
            adj[u] |= 1 << v
            adj[v] |= 1 << u

    @lru_cache(maxsize=None)
    def best(free):
        if not free:
            return 0
        v = (free & -free).bit_length() - 1
        rest = free & ~(1 << v)
        answer = best(rest)
        options = adj[v] & rest
        while options:
            w = options & -options
            answer = max(answer, 1 + best(rest & ~w))
            options ^= w
        return answer

    return best((1 << n) - 1)


def cycle(n, start=0):
    return [(start + i, start + (i + 1) % n) for i in range(n)]


PETERSEN = cycle(5) + [(i, i + 5) for i in range(5)] + [(5 + i, 5 + (i + 2) % 5) for i in range(5)]


def run(*args, stdin=""):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class Matching(unittest.TestCase):
    def check(self, n, edges, expected=None):
        mate = maximum_matching(n, edges)
        allowed = set(edges) | {(v, u) for u, v in edges}
        for v, w in enumerate(mate):
            if w != -1:
                self.assertEqual(mate[w], v)
                self.assertIn((v, w), allowed)
        size = sum(m != -1 for m in mate) // 2
        if expected is not None:
            self.assertEqual(size, expected, (n, edges))
        # the certificate alone proves the size is maximum
        self.assertEqual(bound(n, edges, barrier(n, edges, mate)), size, (n, edges))
        return size

    def test_small_shapes(self):
        self.check(0, [], 0)
        self.check(3, [], 0)
        self.check(2, [(0, 1)], 1)
        self.check(5, cycle(5), 2)
        self.check(6, [(0, i) for i in range(1, 6)], 1)

    def test_named_graphs(self):
        self.check(10, PETERSEN, 5)
        self.check(9, list(itertools.combinations(range(9), 2)), 4)
        # two triangles joined by a path: needs a path through a blossom
        self.check(8, cycle(3) + cycle(3, 5) + [(2, 3), (3, 4), (4, 5)], 4)

    def test_flower_with_stem(self):
        for length in (3, 5, 7):
            edges = [(0, 1), (1, 2)] + cycle(length, 2) + [(2 + length // 2, 2 + length)]
            self.check(3 + length, edges, brute(3 + length, edges))

    def test_every_graph_up_to_six_vertices(self):
        for n in range(1, 7):
            pairs = list(itertools.combinations(range(n), 2))
            for mask in range(1 << len(pairs)):
                edges = [p for i, p in enumerate(pairs) if mask >> i & 1]
                self.check(n, edges, brute(n, edges))

    def test_random_graphs_against_brute_force(self):
        rng = random.Random(20261230)
        for _ in range(3000):
            n = rng.randint(7, 14)
            pairs = list(itertools.combinations(range(n), 2))
            edges = rng.sample(pairs, rng.randint(0, min(len(pairs), 2 * n)))
            rng.shuffle(edges)
            self.check(n, edges, brute(n, edges))

    def test_large_graphs_are_certified(self):
        rng = random.Random(7)
        for _ in range(20):
            n = 150
            edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(50, 300))]
            self.check(n, edges)

    def test_loops_and_repeated_edges(self):
        edges = [(0, 0), (0, 1), (1, 0), (0, 1), (2, 2)]
        self.assertEqual(maximum_matching(3, edges), [1, 0, -1])

    def test_bad_arguments(self):
        for n, edges in [(-1, []), (2, [(0, 2)]), (2, [(-1, 0)])]:
            with self.assertRaises(ValueError):
                maximum_matching(n, edges)

    def test_barrier_refuses_a_matching_that_can_grow(self):
        with self.assertRaises(ValueError):
            barrier(2, [(0, 1)], [-1, -1])


class CommandLine(unittest.TestCase):
    def test_parse(self):
        names, edges = parse(["# comment\n", "\n", "a b\n", "b c\n"])
        self.assertEqual((names, edges), (["a", "b", "c"], [(0, 1), (1, 2)]))

    def test_output_and_proof(self):
        code, out, _ = run("--proof", stdin="hub a\nhub b\nhub c\n")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ["size 1", "hub a", "barrier: hub", "bound 1"])

    def test_file_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "g.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("x y\n")
            self.assertEqual(run(path)[:2], (0, "size 1\nx y\n"))

    def test_errors(self):
        code, _, err = run(stdin="a b c\n")
        self.assertEqual(code, 1)
        self.assertIn("line 1", err)
        self.assertEqual(run("no-such-file")[0], 1)
        self.assertEqual(run("--nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
