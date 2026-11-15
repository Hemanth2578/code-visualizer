"""Each catalog entry has a reference program with inline input. These tests
check that every one traces cleanly and yields the data its view depends on.
The same programs drive the browser check of view selection."""

from pathlib import Path

import pytest

from app.catalog import CATALOG
from app.tracer.runner import run_code

EXAMPLES = Path(__file__).parents[1] / "app" / "catalog" / "examples"

# file stem: (catalog id, expected stdout, variable the view binds to or None)
PROGRAMS = {
    "bubble_sort": ("bubble_sort", "[1, 2, 3, 5, 7, 9]\n", "arr"),
    "insertion_sort": ("insertion_sort", "[1, 2, 3, 5, 7, 9]\n", "arr"),
    "merge_sort": ("merge_sort", "[1, 2, 3, 5, 7, 9]\n", "arr"),
    "quick_sort": ("quick_sort", "[1, 2, 3, 5, 7, 9]\n", "arr"),
    "binary_search": ("binary_search", "5\n", "arr"),
    "two_pointers": ("two_pointers", "(4, 11)\n", "arr"),
    "sliding_window": ("sliding_window", "9\n", "arr"),
    "fibonacci_tabulation": ("fibonacci", "55\n", "dp"),
    "fibonacci_memo": ("fibonacci", "21\n", None),
    "knapsack": ("knapsack_01", "9\n", "dp"),
    "lcs": ("lcs", "4\n", "dp"),
    "edit_distance": ("edit_distance", "3\n", "dp"),
    "coin_change": ("coin_change", "3\n", "dp"),
    "lis": ("lis", "4\n", "dp"),
    "n_queens": ("n_queens", "2\n", None),
    "subsets": ("subsets", "8\n", None),
    "bfs": ("bfs", "[0, 1, 2, 3, 4, 5]\n", "graph"),
    "dfs": ("dfs", "[0, 1, 3, 5, 2, 4]\n", "graph"),
    "dijkstra": ("dijkstra", "{0: 0, 1: 3, 2: 1, 3: 4, 4: 7}\n", "graph"),
    "topological_sort": ("topological_sort", "[0, 1, 2, 3, 4]\n", "graph"),
    "prim": ("prim", "16\n", "graph"),
    "kruskal": ("kruskal", "16\n", "edges"),
    "bellman_ford": ("bellman_ford", "[0, 4, 1, 5]\n", "edges"),
    "selection_sort": ("selection_sort", "[1, 2, 3, 5, 7, 9]\n", "arr"),
    "heap_sort": ("heap_sort", "[1, 2, 3, 5, 7, 9]\n", "arr"),
    "counting_sort": ("counting_sort", "[1, 2, 2, 3, 3, 4, 8]\n", "arr"),
    "linear_search": ("linear_search", "4\n", "arr"),
    "permutations": ("permutations", "6\n", None),
    "bst_insert": ("bst_insert", "4\n", "root"),
    "bst_search": ("bst_search", "True 2\n", "root"),
    "bst_delete": ("bst_delete", "[1, 4, 6, 8, 10, 14]\n", "root"),
    "inorder_traversal": ("inorder_traversal", "[1, 3, 4, 6, 8, 10, 14]\n", "root"),
    "preorder_traversal": ("preorder_traversal", "[8, 3, 1, 6, 4, 10, 14]\n", "root"),
    "postorder_traversal": ("postorder_traversal", "[1, 4, 6, 3, 14, 10, 8]\n", "root"),
    "level_order_traversal": ("level_order_traversal", "[8, 3, 10, 1, 6, 14, 4]\n", "root"),
    "binary_heap": ("binary_heap", "[1, 2, 3]\n", "heap"),
    "stack": ("stack", "False\n", "stack"),
    "queue": ("queue", "[3, 7, 1, 9]\n", "queue"),
    "linked_list": ("linked_list", "10\n", "head"),
    "hash_map": ("hash_map", "[[4], [13], [10, 22], [7]]\n", "buckets"),
    "segment_tree": ("segment_tree", "9\n", "tree"),
    "fenwick_tree": ("fenwick_tree", "11\n", "bit"),
}

SORTS = {"bubble_sort", "insertion_sort", "merge_sort", "quick_sort", "selection_sort", "heap_sort"}
RECURSIVE = {
    "merge_sort", "quick_sort", "fibonacci_memo", "n_queens", "subsets", "dfs", "permutations",
    "bst_insert", "bst_delete", "inorder_traversal", "preorder_traversal", "postorder_traversal",
}
TREES = {s for s, (catalog_id, _, _) in PROGRAMS.items() if catalog_id.startswith("bst_")
         or catalog_id.endswith("_traversal") or catalog_id == "linked_list"}
# Bound to something other than a flat list of ints or a 2D table.
OTHER_SHAPES = {"stack", "queue", "hash_map"}
GRAPHS = {s for s, (catalog_id, _, _) in PROGRAMS.items() if catalog_id in {
    "bfs", "dfs", "dijkstra", "topological_sort", "prim", "kruskal", "bellman_ford"
}}


def trace(stem):
    return run_code((EXAMPLES / f"{stem}.py").read_text(encoding="utf-8"))


def lookup(event, name):
    if name in event["locals"]:
        return event["locals"][name]
    return (event.get("globals") or {}).get(name)


def test_every_catalog_entry_serves_its_own_program():
    for entry in CATALOG:
        assert entry.example, entry.id
    # Distinct programs: selecting a different algorithm must change the code.
    assert len({entry.example for entry in CATALOG}) == len(CATALOG)
    fib = next(a for a in CATALOG if a.id == "fibonacci")
    assert fib.example == (EXAMPLES / "fibonacci_tabulation.py").read_text(encoding="utf-8")


def test_every_catalog_entry_has_a_program():
    assert {catalog_id for catalog_id, _, _ in PROGRAMS.values()} == {a.id for a in CATALOG}
    assert {p.stem for p in EXAMPLES.glob("*.py")} == set(PROGRAMS)


@pytest.mark.parametrize("stem", sorted(PROGRAMS))
def test_program_traces_cleanly(stem):
    _, stdout, _ = PROGRAMS[stem]
    result = trace(stem)
    assert result["error"] is None
    assert result["truncated"] is False
    assert result["stdout"] == stdout
    assert 0 < len(result["events"]) < 5000


@pytest.mark.parametrize("stem", sorted(GRAPHS))
def test_graph_variable_is_an_adjacency_dict_or_an_edge_list(stem):
    catalog_id, _, name = PROGRAMS[stem]
    entry = next(a for a in CATALOG if a.id == catalog_id)
    assert entry.view == "graph"
    assert name in entry.var_hints
    result = trace(stem)
    seen = [v for v in (lookup(e, name) for e in result["events"]) if v is not None]
    assert seen
    assert all(v == seen[0] for v in seen), "the graph should not change during the run"
    graph = seen[0]
    if name == "graph":
        assert graph["t"] == "dict"
        keys = [k for k, _ in graph["v"]]
        for _, neighbors in graph["v"]:
            assert neighbors["t"] == "list"
            for item in neighbors["v"]:
                target = item if isinstance(item, int) else item["v"][0]
                assert target in keys
    else:
        assert graph["t"] == "list"
        assert all(edge["t"] == "tuple" and edge["len"] == 3 for edge in graph["v"])


def _count_nodes(node, links):
    if not isinstance(node, dict) or node.get("t") != "obj":
        return 0
    return 1 + sum(_count_nodes(node["v"].get(link), links) for link in links)


@pytest.mark.parametrize("stem", sorted(TREES))
def test_tree_variable_is_fully_captured(stem):
    catalog_id, _, name = PROGRAMS[stem]
    entry = next(a for a in CATALOG if a.id == catalog_id)
    assert entry.view == "tree"
    assert name in entry.var_hints
    result = trace(stem)
    sizes = [
        _count_nodes(v, ("next",) if stem == "linked_list" else ("left", "right"))
        for v in (lookup(e, name) for e in result["events"])
        if v is not None
    ]
    # The whole structure is in the snapshot, deeper than the three-level container cap.
    assert max(sizes) == (4 if stem == "linked_list" else 7)
    assert '"more"' not in str(result["events"]).replace("'", '"')


def test_other_data_structure_shapes():
    stack = [lookup(e, "stack") for e in trace("stack")["events"]]
    assert {"t": "list", "v": ["{", "[", "("], "len": 3} in stack
    queue = [lookup(e, "queue") for e in trace("queue")["events"]]
    assert {"t": "deque", "v": [3, 7, 1, 9], "len": 4} in queue
    buckets = lookup(trace("hash_map")["events"][-1], "buckets")
    assert [row["v"] for row in buckets["v"]] == [[4], [13], [10, 22], [7]]


@pytest.mark.parametrize(
    "stem",
    sorted(s for s in PROGRAMS if PROGRAMS[s][2] and s not in GRAPHS | TREES | OTHER_SHAPES),
)
def test_bound_variable_is_a_list_wherever_it_is_visible(stem):
    catalog_id, _, name = PROGRAMS[stem]
    view = next(a.view for a in CATALOG if a.id == catalog_id)
    assert name in next(a.var_hints for a in CATALOG if a.id == catalog_id)
    result = trace(stem)
    seen = [v for v in (lookup(e, name) for e in result["events"]) if v is not None]
    assert seen
    assert all(v["t"] == "list" for v in seen)
    last = seen[-1]
    if view == "table" and catalog_id in {"knapsack_01", "lcs", "edit_distance"}:
        widths = {row["len"] for row in last["v"]}
        assert all(row["t"] == "list" for row in last["v"])
        assert len(widths) == 1
    else:
        assert all(isinstance(x, int) for x in last["v"])


@pytest.mark.parametrize("stem", sorted(SORTS))
def test_sorts_record_writes_to_the_array(stem):
    result = trace(stem)
    writes = [e["changes"]["arr"] for e in result["events"] if "arr" in e["changes"]]
    assert writes
    assert all(len(path) == 1 for paths in writes for path in paths)
    assert result["stats"]["array_writes"] >= len(writes)


@pytest.mark.parametrize("stem", ["knapsack", "lcs", "edit_distance"])
def test_2d_tables_record_cell_writes(stem):
    result = trace(stem)
    paths = [p for e in result["events"] for p in e["changes"].get("dp", [])]
    assert paths
    assert all(len(p) == 2 for p in paths)


@pytest.mark.parametrize("stem", sorted(RECURSIVE))
def test_recursive_programs_nest_calls_and_return_values(stem):
    result = trace(stem)
    calls = [e for e in result["events"] if e["kind"] == "call" and e["func"] != "<module>"]
    nested = [
        e for e in calls if sum(1 for f in e["stack"] if f["func"] == e["func"]) > 1
    ]
    assert nested
    returns = [e for e in result["events"] if e["kind"] == "return" and e["func"] == nested[0]["func"]]
    assert returns and all("return_value" in e for e in returns)


@pytest.mark.parametrize("stem", sorted(set(PROGRAMS) - RECURSIVE))
def test_iterative_programs_do_not_recurse(stem):
    result = trace(stem)
    for e in result["events"]:
        funcs = [f["func"] for f in e["stack"]]
        assert len(funcs) == len(set(funcs))
