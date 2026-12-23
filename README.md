# Code Visualizer

A local web app for stepping through Python code. Paste a program on the left, press Run, and replay its execution forward and backward on the right: the current line, the variables, the call stack and the output at every step.

Lists are drawn as bars, DP tables as grids, recursive functions as call trees, adjacency structures as graphs, and linked objects as trees or linked lists. A Complexity tab shows the selected algorithm's reference complexity next to the counters of your run. There is a light and a dark theme. Python only.

## Setup

Requires Python 3.11 or newer.

```bash
conda create -n code-visualizer python=3.13 -y
conda activate code-visualizer
pip install -r requirements.txt
```

## Run

```bash
cd backend
uvicorn app.main:app --reload
```

Open http://localhost:8000.

## Tests

```bash
cd backend
pytest
```

## Using it

- **Input lives in the code.** There is no stdin. Put the test case at the top of the program, e.g. `arr = [5, 2, 9, 1]`. Code that calls `input()` or reads `sys.stdin` stops with "Input must be defined in the code. This tool does not read stdin."
- **Player.** Play/pause, step back, step forward, jump to start or end, drag the scrubber, and choose a speed from 0.5x to 4x.
- **Keyboard.** Space plays or pauses; Left and Right arrows step. Click outside the editor first, since the editor keeps these keys for typing.
- **Tabs.** Variables shows the current function's locals and the globals. Call Stack shows the active frames. Output shows what had been printed by the current step. Complexity is described below.
- Variables that changed at the current step are highlighted.
- Editing the code after a run turns the line highlight off until you run again.
- **Theme.** The button at the top right switches between light and dark. It starts from your system setting and remembers your choice in this browser.

## Views

After a run the app picks what to draw in the top-right area:

| View | Drawn for | Shows |
|---|---|---|
| Array | A list of numbers | One bar per element, changed elements highlighted, swaps animated, index variables as markers under the bars |
| Table | A rectangular list of lists, or a flat list | A grid; cells written at this step flash and the current cell is outlined |
| Recursion | A function that calls itself | The call tree; the active call is highlighted and finished calls show their return value. Click a call to jump to it |
| Graph | A dict of neighbour lists, a list of neighbour lists, or a list of edges | Nodes on a circle with edge weights; the current node, the neighbour being examined, the frontier and visited nodes are coloured, and distances are labelled |
| Tree | Objects linked by `left` / `right`, or by `next` | A binary tree, or a linked list as a chain. A node is highlighted and labelled when another variable at this step (`node`, `cur`, ...) holds it |
| Generic | Anything else | The current frame's variables |

**With no algorithm selected**, the choice is: linked objects give the tree view (the largest structure); otherwise an adjacency structure gives the graph view; otherwise a rectangular list of lists gives the table view; otherwise a list of numbers gives the array view (the list with the most writes); otherwise a recursive function gives the recursion view; otherwise generic.

**With an algorithm selected** from the dropdown next to Run, the app uses that algorithm's view and looks for its usual variable name (`arr`, `a` or `nums` for sorts and searches, `dp` for DP, `graph`, `adj`, `g` or `edges` for graphs, `root` or `head` for trees and linked lists). If your variable has another name, the automatic choice is used. The 41 entries are:

- Sorting and searching: bubble, selection, insertion, merge, quick, heap and counting sort, linear and binary search, two pointers, sliding window.
- DP, recursion and backtracking: Fibonacci, 0/1 knapsack, LCS, edit distance, coin change, LIS, N-Queens, permutations, subsets.
- Graphs: BFS, DFS, Dijkstra, topological sort (Kahn), Prim, Kruskal, Bellman-Ford.
- Trees and data structures: BST insert, search and delete, in-order, pre-order, post-order and level-order traversal, binary heap, stack, queue, linked list, hash map, segment tree, Fenwick tree.

**To override**, use the "Visualize" menu above the view. It lists every list in the run as an array or a table, every graph-shaped variable as a graph, every linked structure as a tree, the recursion tree when there is one, and the generic view. Changing it redraws without re-running.

## Complexity tab

- **Reference.** With an algorithm selected, the tab shows its best, average and worst time and its space, under "Reference: <algorithm>", with a note on what the figures assume. These are the known complexities of that algorithm. They are not measured from your code.
- **This run.** The counters of the last run are always shown: lines executed, function calls, max recursion depth, array writes, peak memory and wall time.
- **n for this run** is the size of the variable bound to the view at the end of the run: `len(arr)` for a list, rows × columns for a table, nodes and edges for a graph, nodes for a tree. It is not available when no variable is bound (the recursion and generic views).
- To see how your code grows, run it on a few input sizes and compare lines executed against n yourself.
- When recording stopped early, the counters cover only the recorded part of the run, and the tab says so.

How the graph view reads your code:

- Graph shapes: `{0: [1, 2], 1: [3]}`, weighted `{0: [(1, 4), (2, 1)]}`, a list of neighbour lists `[[1, 2], [3]]`, or edges `[(0, 1), (1, 2)]` / `[(0, 1, 5)]` as `(u, v, weight)`.
- A dict of neighbour lists is drawn automatically. A list of neighbour lists is drawn automatically when the code loops over it as `for x in adj[u]`. An edge list is drawn when you select a graph algorithm or pick it in the "Visualize" menu.
- Current node: the variable used to index the graph, as in `graph[node]`. Neighbour being examined: the loop variable in `for nxt in graph[node]`. For an edge list, the pair in `for u, v, w in edges`.
- Frontier: a variable named `queue`, `q`, `stack`, `heap`, `pq`, `frontier` or `dq`. Heap entries are read as `(priority, node)`.
- Visited: a variable named `visited`, `seen`, `explored`, `done`, `used`, `in_mst` or `in_tree`, as a set, a list of flags or a dict.
- Distances: a variable named `dist`, `distance`, `distances` or `cost`, as a list or a dict.
- Chosen edges: a list named `mst` or `tree_edges` is highlighted.
- Edges are drawn with arrows unless every edge has its reverse, or Prim or Kruskal is selected.

Things to know:

- Array markers are the variables your code uses to index the bound list (for example `k` in `arr[k]`), plus `i`, `j`, `lo`, `hi`, `mid`, `l` and `r` unless your code uses them only on a different list.
- A list passed to a function under another name (`data` passed as `a`) is followed into that function.
- When the bound list is not visible at a step, its last state is shown dimmed.
- Strings are not drawn as arrays. For a sliding window over a string, use `list(s)` in your code.
- Lists of booleans or strings are not picked automatically, but can be chosen in the "Visualize" menu and are drawn as labelled cells.
- Recursion trees with more than 500 calls show only the active call path and the calls made from it.
- With recursive sorts, the automatic choice is the array view. Pick "Recursion tree" in the menu to see the calls.

## Limits

| Limit | Default | Change it |
|---|---|---|
| Recorded steps | 20,000 | `CODEVIZ_MAX_EVENTS` |
| Run time | 5 seconds | `CODEVIZ_TIMEOUT_S` |
| Trace size | 32 MB | `MAX_TRACE_BYTES` in `backend/app/config.py` |
| Printed output | 64 KB | fixed |
| Memory | 256 MB | fixed |

- When the step or trace-size limit is reached, recording stops and a banner says at which step. The program keeps running, so its output is still complete, but only the recorded steps can be replayed and counted. Shrink the input to see the whole run.
- Every step stores a full snapshot of the variables, so big structures use up the trace-size limit quickly. A 60×60 DP table records about 3,500 steps; a 12×12 one records everything.
- A program that never finishes is stopped at the time limit and reported as a timeout.
- Snapshots are capped: 3 levels of nesting for lists and dicts, 200 items per collection, 200 characters per string. Linked objects such as tree and list nodes go deeper: up to 16 links from the root and 300 objects per variable. Anything beyond a cap is drawn as "…".
- Memory: on macOS and Linux the limit is enforced by the operating system. On Windows it is checked every 1,000 traced events, so a single very large allocation can overshoot before the next check.
- Recursion is reported as `RecursionError` slightly earlier than in a normal run, because tracing uses some of the stack.
- Your code runs in a separate, isolated Python process, never inside the server. This is sized for running your own code on your own machine, not for untrusted code.

## Example

Bubble sort with inline input:

```python
arr = [5, 2, 9, 1, 7]
n = len(arr)
for i in range(n):
    for j in range(n - 1 - i):
        if arr[j] > arr[j + 1]:
            arr[j], arr[j + 1] = arr[j + 1], arr[j]
print(arr)
```

Run it and step through: 41 steps in the array view, ending with `[1, 2, 5, 7, 9]` in the Output tab.

Longest common subsequence, drawn in the table view:

```python
a = "AGGTAB"
b = "GXTXAYB"
m, n = len(a), len(b)
dp = [[0] * (n + 1) for _ in range(m + 1)]
for i in range(1, m + 1):
    for j in range(1, n + 1):
        if a[i - 1] == b[j - 1]:
            dp[i][j] = dp[i - 1][j - 1] + 1
        else:
            dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
print(dp[m][n])
```

This prints `4`. There is one small program like these for every catalog entry in `backend/tests/examples/`.

## Measuring traffic

Only the hosted site is measured. Nothing is recorded when you run the app locally or in Docker.

| Question | Where to look |
|---|---|
| Which searches show the site, and how many click through? | Google Search Console → Performance |
| Is the site indexed? | Google Search Console → Pages |
| How many visits, and from which referrers? | Vercel dashboard → Analytics (page views only, no cookies) |

Setup, once per deployment:

1. In `frontend/index.html`, replace `TOKEN_FROM_SEARCH_CONSOLE` with the token Search Console shows when you add the site as a URL-prefix property.
2. Enable Web Analytics for the project in the Vercel dashboard.
3. Deploy, then click Verify in Search Console.

## Algorithm pages

Each algorithm that has an entry in `backend/app/catalog/pages.json` gets its own page at `/algorithms/<name>/`, plus an index at `/algorithms/` and `/sitemap.xml`. They are plain HTML files in `frontend/`, built from the catalog and `pages.json`, so search engines can read them without running JavaScript. The "Step through" button on each page opens `/?algorithm=<id>`.

To add or change a page:

1. Edit `backend/app/catalog/pages.json`. An entry needs `description` (110–160 characters), `summary`, `how_it_works` (at least 3 steps) and `use_when`. The id must exist in the catalog. Complexities and the example program come from the catalog.
2. Run `python scripts/build_pages.py` and commit the generated files in `frontend/algorithms/` and `frontend/sitemap.xml`.
3. `pytest` fails if the committed files are stale. `python scripts/build_pages.py --check` does the same check on its own.

The site URL in the canonical links and the sitemap is `DEFAULT_SITE_URL` in `backend/app/config.py`. Override it with `CODEVIZ_SITE_URL`, and rebuild, if the site moves to another domain.

## Layout

```
backend/app/main.py              FastAPI app: POST /api/run, GET /api/algorithms, static frontend
backend/app/models.py            request and response schemas
backend/app/config.py            limits
backend/app/catalog/             algorithms.json and its loader
backend/app/tracer/runner.py     spawns the isolated child process, enforces the timeout
backend/app/tracer/tracer.py     sys.settrace tracer that runs inside the child
backend/app/tracer/serialize.py  size-capped snapshots of values
backend/app/pages.py             renders the algorithm pages and the sitemap
backend/app/catalog/pages.json   text of each algorithm page
scripts/build_pages.py           writes frontend/algorithms/ and frontend/sitemap.xml
backend/tests/                   pytest suite
backend/tests/examples/          one reference program per catalog entry
frontend/                        HTML, CSS and ES modules; CodeMirror 5 from a CDN
frontend/js/binding.js           rules that pick the view and the variable
frontend/js/views/               generic, array, table, recursion, graph and tree views
```
