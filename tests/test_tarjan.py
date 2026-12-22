import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "tarjan.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from tarjan import cuts, parse_edges, strongly_connected  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n"), p.stderr.decode("utf-8")


def reach(n, edges, start):
    seen, todo = {start}, [start]
    while todo:
        x = todo.pop()
        for a, b in edges:
            if a == x and b not in seen:
                seen.add(b)
                todo.append(b)
    return seen


def components(nodes, edges):
    """Connected components of an undirected graph restricted to the given nodes."""
    both = [(a, b) for a, b in edges if a in nodes and b in nodes]
    both += [(b, a) for a, b in both]
    left, count = set(nodes), 0
    while left:
        left -= reach(0, both, left.pop())
        count += 1
    return count


def random_graph(rng):
    n = rng.randint(1, 8)
    return n, [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 14))]


class SccTests(unittest.TestCase):
    def test_against_reachability(self):
        rng = random.Random(1)
        for _ in range(4000):
            n, edges = random_graph(rng)
            got = strongly_connected(edges, range(n))
            r = {v: reach(n, edges, v) for v in range(n)}
            want = {frozenset(u for u in range(n) if u in r[v] and v in r[u]) for v in range(n)}
            self.assertEqual({frozenset(c) for c in got}, want, edges)
            self.assertEqual(sum(map(len, got)), n)

    def test_order_is_sinks_first(self):
        rng = random.Random(2)
        for _ in range(2000):
            n, edges = random_graph(rng)
            where = {v: i for i, c in enumerate(strongly_connected(edges, range(n))) for v in c}
            for a, b in edges:
                self.assertLessEqual(where[b], where[a], edges)

    def test_long_cycle_does_not_recurse(self):
        n = 50000
        edges = [(i, (i + 1) % n) for i in range(n)]
        self.assertEqual(len(strongly_connected(edges)), 1)


class CutTests(unittest.TestCase):
    def test_against_deleting_each_thing(self):
        rng = random.Random(3)
        for _ in range(4000):
            n, edges = random_graph(rng)
            bridges, points = cuts(edges, range(n))
            everyone = set(range(n))
            base = components(everyone, edges)
            want_bridges = [i for i in range(len(edges)) if components(everyone, edges[:i] + edges[i + 1:]) > base]
            want_points = {v for v in range(n) if components(everyone - {v}, edges) > base}
            self.assertEqual(bridges, want_bridges, edges)
            self.assertEqual(points, want_points, edges)

    def test_parallel_edges_and_self_loops(self):
        self.assertEqual(cuts([("a", "b"), ("b", "a")]), ([], set()))
        self.assertEqual(cuts([("a", "a"), ("a", "b")]), ([1], set()))

    def test_long_path_does_not_recurse(self):
        n = 50000
        bridges, points = cuts([(i, i + 1) for i in range(n)])
        self.assertEqual((len(bridges), len(points)), (n, n - 1))


class CliTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_edges("# c\na b\n\nz # alone\n"), ([("a", "b")], ["z"]))
        with self.assertRaisesRegex(ValueError, "line 2"):
            parse_edges("a b\na b c\n")

    def test_scc(self):
        code, out, _ = run("scc", "-", stdin=b"a b\nb a\nb c\nd\n")
        self.assertEqual((code, out), (0, "d\nc\na b\n"))

    def test_cuts_with_non_ascii_names(self):
        code, out, _ = run("cuts", "-", stdin="Èkó b\nb c\n".encode("utf-8"))
        self.assertEqual((code, out), (0, "bridge Èkó b\nbridge b c\ncut b\n"))

    def test_errors(self):
        for args, data in ((("scc", "-"), b"a b c\n"), (("scc", "-"), b"\xff\xfe"),
                           (("scc", "missing-file"), b""), (("nope", "-"), b""), ((), b"")):
            code, out, err = run(*args, stdin=data)
            self.assertEqual((code, out), (2, ""), args)
            self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
