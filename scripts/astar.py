#!/usr/bin/env python3
"""Shortest paths on a text grid with A*.

The map is plain text, one row per line:

    #  wall            .  open floor (cost 1)
    S  start           G  goal
    1-9 open floor that costs that much to enter (mud, say)

Moves are up, down, left and right, or with --diagonal also the four diagonals
(a diagonal step costs the same as any other step into that cell, and is refused
when it would cut the corner of a wall, so a path never squeezes between two
touching walls). The heuristic is Manhattan distance, or Chebyshev distance
with diagonals; both never overestimate when every cell costs at least 1, so the
path found is a cheapest one. Ties are broken towards deeper nodes so the
search does not wander across flat plateaus. Pure stdlib."""

import argparse
import heapq
import sys

WALL = "#"


class GridError(ValueError):
    pass


def parse_grid(text):
    """Return (rows, start, goal). rows is a list of equal-width strings."""
    rows = text.replace("\r\n", "\n").split("\n")
    while rows and rows[-1] == "":
        rows.pop()
    if not rows:
        raise GridError("the map is empty")
    width = len(rows[0])
    start = goal = None
    for y, row in enumerate(rows):
        if len(row) != width:
            raise GridError(f"row {y + 1} is {len(row)} wide, expected {width}")
        for x, ch in enumerate(row):
            if ch == "S":
                if start is not None:
                    raise GridError("more than one S")
                start = (x, y)
            elif ch == "G":
                if goal is not None:
                    raise GridError("more than one G")
                goal = (x, y)
            elif ch not in ".#123456789":
                raise GridError(f"unknown character {ch!r} at row {y + 1}, column {x + 1}")
    if start is None:
        raise GridError("no S on the map")
    if goal is None:
        raise GridError("no G on the map")
    return rows, start, goal


def cost_of(ch):
    return int(ch) if ch.isdigit() else 1


def find_path(rows, start, goal, diagonal=False):
    """Cheapest path from start to goal as (cost, [(x, y), ...]), or None."""
    h_, w_ = len(rows), len(rows[0])
    steps = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        steps += [(1, 1), (1, -1), (-1, 1), (-1, -1)]

    def heuristic(p):
        dx, dy = abs(p[0] - goal[0]), abs(p[1] - goal[1])
        return max(dx, dy) if diagonal else dx + dy

    def open_cell(x, y):
        return 0 <= x < w_ and 0 <= y < h_ and rows[y][x] != WALL

    best = {start: 0}
    parent = {}
    counter = 0
    # (f, -g, tie, node): among equal f, prefer the larger g (closer to the goal)
    heap = [(heuristic(start), 0, counter, start)]
    done = set()
    while heap:
        _, _, _, node = heapq.heappop(heap)
        if node in done:
            continue
        if node == goal:
            path = [node]
            while node in parent:
                node = parent[node]
                path.append(node)
            return best[goal], path[::-1]
        done.add(node)
        x, y = node
        g = best[node]
        for dx, dy in steps:
            nx, ny = x + dx, y + dy
            if not open_cell(nx, ny):
                continue
            if dx and dy and not (open_cell(x + dx, y) and open_cell(x, y + dy)):
                continue  # no cutting a wall's corner
            nxt = (nx, ny)
            ng = g + cost_of(rows[ny][nx])
            if ng < best.get(nxt, float("inf")):
                best[nxt] = ng
                parent[nxt] = node
                counter += 1
                heapq.heappush(heap, (ng + heuristic(nxt), -ng, counter, nxt))
    return None


def draw(rows, path):
    """The map with the path marked by `*` (S and G stay visible)."""
    grid = [list(r) for r in rows]
    for x, y in path:
        if grid[y][x] not in "SG":
            grid[y][x] = "*"
    return "\n".join("".join(r) for r in grid)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="astar.py",
        description="Find a cheapest path across a text map with A*.",
        epilog="Exit 0 if a path was found, 1 if there is none or the map is invalid, 2 for a usage error.",
    )
    ap.add_argument("file", nargs="?", default="-", help="map file (default: stdin)")
    ap.add_argument("--diagonal", action="store_true", help="allow diagonal moves")
    args = ap.parse_args(argv)
    try:
        if args.file == "-":
            text = sys.stdin.read()
        else:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
        rows, start, goal = parse_grid(text)
    except (OSError, UnicodeDecodeError, GridError) as err:
        print(f"astar: {err}", file=sys.stderr)
        return 1
    found = find_path(rows, start, goal, args.diagonal)
    if found is None:
        print("astar: no path from S to G", file=sys.stderr)
        return 1
    cost, path = found
    print(draw(rows, path))
    print(f"cost {cost}, {len(path) - 1} steps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
