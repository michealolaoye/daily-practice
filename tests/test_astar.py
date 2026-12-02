import heapq
import os
import random
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import astar  # noqa: E402
from astar import GridError, draw, find_path, parse_grid  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "astar.py")


def solve(text, diagonal=False):
    rows, start, goal = parse_grid(text)
    return rows, start, goal, find_path(rows, start, goal, diagonal)


def dijkstra(rows, start, goal, diagonal):
    """Reference answer: plain Dijkstra, no heuristic, written separately."""
    h, w = len(rows), len(rows[0])
    moves = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        moves += [(1, 1), (1, -1), (-1, 1), (-1, -1)]

    def ok(x, y):
        return 0 <= x < w and 0 <= y < h and rows[y][x] != "#"

    dist = {start: 0}
    heap = [(0, start)]
    while heap:
        d, (x, y) = heapq.heappop(heap)
        if d > dist[(x, y)]:
            continue
        if (x, y) == goal:
            return d
        for dx, dy in moves:
            nx, ny = x + dx, y + dy
            if not ok(nx, ny):
                continue
            if dx and dy and not (ok(x + dx, y) and ok(x, y + dy)):
                continue
            ch = rows[ny][nx]
            nd = d + (int(ch) if ch.isdigit() else 1)
            if nd < dist.get((nx, ny), 1 << 60):
                dist[(nx, ny)] = nd
                heapq.heappush(heap, (nd, (nx, ny)))
    return None


def check_path(rows, path, diagonal, start, goal):
    """The path starts and ends right, never enters a wall, moves one step at a time."""
    assert path[0] == start and path[-1] == goal
    total = 0
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        assert max(dx, dy) == 1, "jumped"
        assert diagonal or dx + dy == 1, "diagonal step without --diagonal"
        assert rows[y2][x2] != "#", "walked into a wall"
        if dx and dy:
            assert rows[y1][x2] != "#" and rows[y2][x1] != "#", "cut a corner"
        ch = rows[y2][x2]
        total += int(ch) if ch.isdigit() else 1
    return total


class ParseTests(unittest.TestCase):
    def test_finds_start_and_goal(self):
        rows, start, goal = parse_grid("S.#\n..G\n")
        self.assertEqual((rows, start, goal), (["S.#", "..G"], (0, 0), (2, 1)))

    def test_crlf_and_trailing_blank_lines(self):
        rows, start, goal = parse_grid("S.\r\n.G\r\n\r\n")
        self.assertEqual(rows, ["S.", ".G"])

    def test_bad_maps(self):
        cases = {
            "": "empty",
            "S.\n.": "row 2 is 1 wide",
            "S.\n.x": "unknown character 'x' at row 2, column 2",
            "S.S\n..G": "more than one S",
            "S.G\n..G": "more than one G",
            "..\n.G": "no S",
            "S.\n..": "no G",
        }
        for text, msg in cases.items():
            with self.assertRaisesRegex(GridError, msg, msg=repr(text)):
                parse_grid(text)


class PathTests(unittest.TestCase):
    def test_straight_line(self):
        rows, start, goal, found = solve("S..G")
        self.assertEqual(found, (3, [(0, 0), (1, 0), (2, 0), (3, 0)]))

    def test_start_next_to_goal(self):
        self.assertEqual(solve("SG")[3][0], 1)

    def test_goes_around_a_wall(self):
        text = "S#G\n.#.\n..."
        cost, path = solve(text)[3]
        self.assertEqual(cost, 6)
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (2, 0))

    def test_no_path(self):
        self.assertIsNone(solve("S#G")[3])
        self.assertIsNone(solve("S.#\n##.\n..G")[3])

    def test_mud_is_worth_avoiding(self):
        # Straight across costs 9+1 = 10; the long way round costs 6.
        text = "S9G\n...\n"
        cost, path = solve(text)[3]
        self.assertEqual(cost, 4)
        self.assertNotIn((1, 0), path)

    def test_mud_is_crossed_when_the_detour_is_dearer(self):
        text = "S2G\n###\n"
        self.assertEqual(solve(text)[3][0], 3)

    def test_diagonal_shortcut(self):
        text = "S..\n...\n..G"
        self.assertEqual(solve(text)[3][0], 4)
        self.assertEqual(solve(text, diagonal=True)[3][0], 2)

    def test_diagonal_will_not_cut_a_corner(self):
        # Squeezing between the two touching walls would cost 1; it is refused.
        text = "S#\n#G"
        self.assertIsNone(solve(text, diagonal=True)[3])
        # One open side is still not enough: both orthogonal cells must be open.
        text = "S#\n.G"
        cost, _ = solve(text, diagonal=True)[3]
        self.assertEqual(cost, 2)

    def test_the_cost_does_not_include_the_start_cell(self):
        rows, start, goal = parse_grid("S5G")
        self.assertEqual(find_path(rows, start, goal)[0], 6)

    def test_matches_dijkstra_on_random_maps(self):
        rng = random.Random(20261123)
        for trial in range(300):
            w, h = rng.randint(2, 10), rng.randint(1, 9)
            cells = [[rng.choice("..." "#" "#" "1234" if trial % 3 else "..###") for _ in range(w)] for _ in range(h)]
            spots = rng.sample([(x, y) for y in range(h) for x in range(w)], 2) if w * h >= 2 else None
            if spots is None:
                continue
            (sx, sy), (gx, gy) = spots
            cells[sy][sx] = "S"
            cells[gy][gx] = "G"
            text = "\n".join("".join(r) for r in cells)
            for diagonal in (False, True):
                rows, start, goal = parse_grid(text)
                found = find_path(rows, start, goal, diagonal)
                want = dijkstra(rows, start, goal, diagonal)
                label = f"{text!r} diagonal={diagonal}"
                if want is None:
                    self.assertIsNone(found, label)
                else:
                    self.assertIsNotNone(found, label)
                    cost, path = found
                    self.assertEqual(cost, want, label)
                    self.assertEqual(check_path(rows, path, diagonal, start, goal), cost, label)

    def test_a_big_open_grid_is_fast_enough(self):
        row = "." * 120
        rows = ["S" + row[1:]] + [row] * 118 + [row[:-1] + "G"]
        found = find_path(rows, (0, 0), (119, 119))
        self.assertEqual(found[0], 238)


class DrawTests(unittest.TestCase):
    def test_marks_the_path_and_keeps_s_and_g(self):
        rows, start, goal, found = solve("S.G\n#.#")
        self.assertEqual(draw(rows, found[1]), "S*G\n#.#")


class CliTests(unittest.TestCase):
    def run_cli(self, text, *args):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=text, capture_output=True, text=True)
        return r.returncode, r.stdout.replace("\r\n", "\n"), r.stderr

    def test_draws_and_reports_cost(self):
        code, out, _ = self.run_cli("S..\n##.\n..G\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "S**\n##*\n..G\ncost 4, 4 steps\n")

    def test_diagonal_flag(self):
        code, out, _ = self.run_cli("S..\n...\n..G\n", "--diagonal")
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("cost 2, 2 steps\n"))

    def test_no_path_exits_1(self):
        code, out, err = self.run_cli("S#G\n")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no path", err)

    def test_bad_map_exits_1(self):
        code, _, err = self.run_cli("S.\n.?\n")
        self.assertEqual(code, 1)
        self.assertIn("unknown character", err)

    def test_missing_file_exits_1(self):
        r = subprocess.run([sys.executable, "-I", SCRIPT, "no-such-map.txt"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stderr.startswith("astar: "))

    def test_unknown_option_exits_2(self):
        self.assertEqual(self.run_cli("S.G", "--nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
