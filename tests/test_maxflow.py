import itertools
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "maxflow.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from maxflow import max_flow, parse_edges  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n"), p.stderr.decode("utf-8")


def brute_min_cut(n, edges, source, sink):
    """Independent reference: try every source-side set."""
    others = [v for v in range(n) if v not in (source, sink)]
    best = None
    for size in range(len(others) + 1):
        for chosen in itertools.combinations(others, size):
            side = {source, *chosen}
            total = sum(c for u, v, c in edges if u in side and v not in side)
            best = total if best is None else min(best, total)
    return best


def random_graph(rng, n, m, top):
    return [(rng.randrange(n), rng.randrange(n), rng.randint(0, top)) for _ in range(m)]


class MaxFlowTests(unittest.TestCase):
    def check(self, edges, source, sink, result):
        self.assertEqual(len(result.flows), len(edges))
        net = {}
        for (u, v, c), f in zip(edges, result.flows):
            self.assertTrue(0 <= f <= c)
            net[u] = net.get(u, 0) - f
            net[v] = net.get(v, 0) + f
        for node, balance in net.items():
            if node not in (source, sink):
                self.assertEqual(balance, 0)
        self.assertEqual(net.get(sink, 0), result.value)
        self.assertIn(source, result.source_side)
        self.assertNotIn(sink, result.source_side)
        self.assertEqual(sum(edges[i][2] for i in result.cut), result.value)

    def test_textbook_network(self):
        edges = [
            ("s", "a", 16), ("s", "b", 13), ("a", "b", 10), ("b", "a", 4), ("a", "c", 12),
            ("c", "b", 9), ("b", "d", 14), ("d", "c", 7), ("c", "t", 20), ("d", "t", 4),
        ]
        result = max_flow(edges, "s", "t")
        self.assertEqual(result.value, 23)
        self.check(edges, "s", "t", result)

    def test_needs_to_undo_flow(self):
        edges = [("s", "a", 1), ("s", "b", 1), ("a", "b", 1), ("a", "t", 1), ("b", "t", 1)]
        result = max_flow(edges, "s", "t")
        self.assertEqual(result.value, 2)
        self.check(edges, "s", "t", result)

    def test_against_brute_force_min_cut(self):
        rng = random.Random(1)
        for _ in range(3000):
            n = rng.randint(2, 7)
            edges = random_graph(rng, n, rng.randint(0, 18), rng.choice([1, 3, 20]))
            result = max_flow(edges, 0, n - 1)
            self.assertEqual(result.value, brute_min_cut(n, edges, 0, n - 1), edges)
            self.check(edges, 0, n - 1, result)

    def test_larger_graphs_certify_themselves(self):
        rng = random.Random(2)
        for _ in range(100):
            edges = random_graph(rng, 60, 400, 1000)
            self.check(edges, 0, 59, max_flow(edges, 0, 59))

    def test_edge_order_does_not_change_the_value(self):
        rng = random.Random(3)
        for _ in range(200):
            edges = random_graph(rng, 8, 30, 9)
            value = max_flow(edges, 0, 7).value
            shuffled = rng.sample(edges, len(edges))
            self.assertEqual(max_flow(shuffled, 0, 7).value, value)

    def test_scaling_capacities_scales_the_value(self):
        rng = random.Random(4)
        for _ in range(100):
            edges = random_graph(rng, 7, 20, 9)
            big = [(u, v, c * 10 ** 30) for u, v, c in edges]
            self.assertEqual(max_flow(big, 0, 6).value, max_flow(edges, 0, 6).value * 10 ** 30)

    def test_bipartite_matching(self):
        rng = random.Random(5)
        for _ in range(200):
            pairs = [(a, b) for a in range(5) for b in range(5) if rng.random() < 0.3]
            best = 0
            for perm in itertools.permutations(range(5)):
                best = max(best, sum((a, perm[a]) in pairs for a in range(5)))
            edges = [("s", ("l", a), 1) for a in range(5)]
            edges += [(("r", b), "t", 1) for b in range(5)]
            edges += [(("l", a), ("r", b), 1) for a, b in pairs]
            self.assertEqual(max_flow(edges, "s", "t").value, best)

    def test_long_chain_does_not_recurse(self):
        edges = [(i, i + 1, 5) for i in range(5000)]
        self.assertEqual(max_flow(edges, 0, 5000).value, 5)

    def test_parallel_self_loop_and_disconnected(self):
        edges = [("s", "t", 2), ("s", "t", 3), ("s", "s", 9)]
        result = max_flow(edges, "s", "t")
        self.assertEqual((result.value, result.flows), (5, [2, 3, 0]))
        self.assertEqual(max_flow([], "s", "t").value, 0)

    def test_accepts_a_generator(self):
        self.assertEqual(max_flow((e for e in [("s", "t", 4)]), "s", "t").cut, [0])

    def test_bad_input(self):
        self.assertRaises(ValueError, max_flow, [], "s", "s")
        self.assertRaises(ValueError, max_flow, [("s", "t", -1)], "s", "t")
        self.assertRaises(TypeError, max_flow, [("s", "t", 1.5)], "s", "t")
        self.assertRaises(TypeError, max_flow, [("s", "t", True)], "s", "t")

    def test_parse(self):
        self.assertEqual(parse_edges("# c\n\ns t 3 # x\n"), [("s", "t", 3)])
        for text in ("s t", "s t -1", "s t 1.5", "s t ²", "s t 1 2"):
            with self.assertRaisesRegex(ValueError, "line 2"):
                parse_edges("s a 1\n" + text)


class CliTests(unittest.TestCase):
    def test_stdin_and_output(self):
        code, out, _ = run("-", "s", "t", stdin=b"s a 3\na t 2\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "max flow: 2\nflows:\n  s -> a  2/3\n  a -> t  2/2\nmin cut:\n  a -> t  2\n")

    def test_file_with_bom_and_non_ascii_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "g.txt")
            with open(path, "w", encoding="utf-8-sig") as handle:
                handle.write("Lagos Ìbàdàn 4\n")
            code, out, _ = run(path, "Lagos", "Ìbàdàn")
        self.assertEqual(code, 0)
        self.assertIn("Lagos -> Ìbàdàn  4/4", out)

    def test_zero_flow_exits_1(self):
        code, out, _ = run("-", "s", "t", stdin=b"t s 3\n")
        self.assertEqual(code, 1)
        self.assertIn("max flow: 0", out)

    def test_errors_exit_2(self):
        for args, data in (
            (("-", "s", "t"), b"s t x\n"),
            (("-", "s", "z"), b"s t 1\n"),
            (("-", "s", "s"), b"s t 1\n"),
            (("-", "s", "t"), b"\xff\xfe\x00"),
            (("no-such-file", "s", "t"), b""),
            (("-",), b""),
        ):
            code, out, err = run(*args, stdin=data)
            self.assertEqual((code, out), (2, ""), args)
            self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
