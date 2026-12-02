# astar.py

Finds a cheapest path across a text map with A*, and draws it. Pure stdlib.

## Why

I know A* as "Dijkstra with a guess", but the details are where it goes wrong:
the guess must never overestimate, a node can be reached again by a cheaper
route, and diagonal moves have their own traps. Having a small version with a
plain Dijkstra to check it against makes those details testable.

## API

```python
from astar import parse_grid, find_path, draw

rows, start, goal = parse_grid("S..\n##.\n..G\n")
cost, path = find_path(rows, start, goal)            # (4, [(0,0), (1,0), (2,0), (2,1), (2,2)])
find_path(rows, start, goal, diagonal=True)          # diagonals allowed
print(draw(rows, path))                              # the map with the path as *
```

Map characters: `#` wall, `.` floor (cost 1), `S` start, `G` goal, `1`-`9`
floor that costs that much to *enter*. Coordinates are `(x, y)` with `(0, 0)`
at the top left. `find_path` returns `None` when there is no path.
`parse_grid` raises `GridError` for a ragged, empty or malformed map, a
missing or repeated `S`/`G`, or an unknown character. The start cell itself
costs nothing.

## CLI usage

```
astar.py [--diagonal] [FILE]
```

Reads the map from `FILE` or stdin, prints it with the path drawn as `*`, then
`cost N, M steps`.

## Real example

```
$ printf 'S..#....\n.#.#.##.\n.#...#..\n.####.#.\n...2...G\n' | python scripts/astar.py
S..#....
*#.#.##.
*#...#..
*####.#.
*******G
cost 12, 11 steps

$ printf 'S.#\n##.\n..G\n' | python scripts/astar.py; echo "exit $?"
astar: no path from S to G
exit 1
```

The example takes the long way down the left side rather than through the
open cells in the middle, because the middle is walled off from the goal.

## Exit codes

- `0` - a path was found.
- `1` - no path, an invalid map, or an unreadable file.
- `2` - usage error.

## Design notes

- **Heuristic.** Manhattan distance for four-way movement, Chebyshev
  (`max(dx, dy)`) with diagonals. Every step costs at least 1, so neither
  overestimates, and that is what makes the first time the goal comes off the
  queue the cheapest one.
- **Lazy updates.** There is no decrease-key in `heapq`, so a better route to
  a node pushes a second entry and the stale one is skipped when it comes up.
- **Tie-breaking.** Among equal estimates the node with the larger cost so far
  goes first, which keeps the search from fanning out over a big flat grid.
- **No corner cutting.** A diagonal step needs both orthogonal neighbours
  open, so a path can't squeeze between two walls that only touch at a corner.
  Two touching walls form a closed door.
- **Weights are for entering a cell.** A mud cell costs its digit whichever
  way you come in, which keeps the heuristic admissible as long as the lowest
  cost is 1.

## Running the tests

```
python tests/test_astar.py
```

21 tests: parsing and every kind of malformed map, hand-checked paths (walls,
mud, no path, corner rules), and 300 random maps (each solved four-way and
with diagonals) compared against a separate plain Dijkstra, with the returned
path also checked step by step: starts and ends right, never enters a wall,
cuts no corner and adds up to the reported cost. CLI output and exit codes are
covered too.
