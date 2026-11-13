import json

import pytest
from pydantic import ValidationError

from app.catalog import CATALOG, load_catalog

N_LOG_N = "O(n log n)"
N2 = "O(n²)"
V_E = "O(V + E)"
LOG_N = "O(log n)"

# Written out here independently of algorithms.json, so a typo in either fails.
# id: (view, best, average, worst, space)
EXPECTED = {
    "bubble_sort": ("array", "O(n)", N2, N2, "O(1)"),
    "insertion_sort": ("array", "O(n)", N2, N2, "O(1)"),
    "merge_sort": ("array", N_LOG_N, N_LOG_N, N_LOG_N, "O(n)"),
    "quick_sort": ("array", N_LOG_N, N_LOG_N, N2, "O(log n)"),
    "binary_search": ("array", "O(1)", "O(log n)", "O(log n)", "O(1)"),
    "two_pointers": ("array", "O(n)", "O(n)", "O(n)", "O(1)"),
    "sliding_window": ("array", "O(n)", "O(n)", "O(n)", "O(1)"),
    "fibonacci": ("table", "O(n)", "O(n)", "O(n)", "O(n)"),
    "knapsack_01": ("table", "O(n·W)", "O(n·W)", "O(n·W)", "O(n·W)"),
    "lcs": ("table", "O(m·n)", "O(m·n)", "O(m·n)", "O(m·n)"),
    "edit_distance": ("table", "O(m·n)", "O(m·n)", "O(m·n)", "O(m·n)"),
    "coin_change": ("table", "O(amount·coins)", "O(amount·coins)", "O(amount·coins)", "O(amount)"),
    "lis": ("table", N2, N2, N2, "O(n)"),
    "n_queens": ("recursion", "O(n!)", "O(n!)", "O(n!)", "O(n)"),
    "subsets": ("recursion", "O(n·2ⁿ)", "O(n·2ⁿ)", "O(n·2ⁿ)", "O(n)"),
    "bfs": ("graph", V_E, V_E, V_E, "O(V)"),
    "dfs": ("graph", V_E, V_E, V_E, "O(V)"),
    "dijkstra": ("graph", "O((V + E) log V)", "O((V + E) log V)", "O((V + E) log V)", V_E),
    "topological_sort": ("graph", V_E, V_E, V_E, "O(V)"),
    "prim": ("graph", "O(E log V)", "O(E log V)", "O(E log V)", V_E),
    "kruskal": ("graph", "O(E log E)", "O(E log E)", "O(E log E)", V_E),
    "bellman_ford": ("graph", "O(E)", "O(V·E)", "O(V·E)", "O(V)"),
    "selection_sort": ("array", N2, N2, N2, "O(1)"),
    "heap_sort": ("array", N_LOG_N, N_LOG_N, N_LOG_N, "O(1)"),
    "counting_sort": ("array", "O(n + k)", "O(n + k)", "O(n + k)", "O(n + k)"),
    "linear_search": ("array", "O(1)", "O(n)", "O(n)", "O(1)"),
    "permutations": ("recursion", "O(n·n!)", "O(n·n!)", "O(n·n!)", "O(n)"),
    "bst_insert": ("tree", "O(1)", LOG_N, "O(n)", "O(h)"),
    "bst_search": ("tree", "O(1)", LOG_N, "O(n)", "O(1)"),
    "bst_delete": ("tree", "O(1)", LOG_N, "O(n)", "O(h)"),
    "inorder_traversal": ("tree", "O(n)", "O(n)", "O(n)", "O(h)"),
    "preorder_traversal": ("tree", "O(n)", "O(n)", "O(n)", "O(h)"),
    "postorder_traversal": ("tree", "O(n)", "O(n)", "O(n)", "O(h)"),
    "level_order_traversal": ("tree", "O(n)", "O(n)", "O(n)", "O(n)"),
    "binary_heap": ("array", "O(1)", LOG_N, LOG_N, "O(1)"),
    "stack": ("array", "O(1)", "O(1)", "O(1)", "O(n)"),
    "queue": ("array", "O(1)", "O(1)", "O(1)", "O(n)"),
    "linked_list": ("tree", "O(1)", "O(n)", "O(n)", "O(1)"),
    "hash_map": ("table", "O(1)", "O(1)", "O(n)", "O(n)"),
    "segment_tree": ("array", "O(1)", LOG_N, LOG_N, "O(n)"),
    "fenwick_tree": ("array", "O(1)", LOG_N, LOG_N, "O(n)"),
}


def test_catalog_has_exactly_the_expected_entries():
    assert [a.id for a in CATALOG].count("merge_sort") == 1
    assert {a.id for a in CATALOG} == set(EXPECTED)
    assert len(CATALOG) == 41


@pytest.mark.parametrize("algorithm_id", sorted(EXPECTED))
def test_complexities_and_view(algorithm_id):
    entry = next(a for a in CATALOG if a.id == algorithm_id)
    view, best, average, worst, space = EXPECTED[algorithm_id]
    assert entry.view == view
    assert (entry.time.best, entry.time.average, entry.time.worst) == (best, average, worst)
    assert entry.space == space


def test_entries_are_complete():
    for entry in CATALOG:
        assert entry.name and entry.note and entry.category
        if entry.view != "recursion":
            assert entry.var_hints, entry.id
    assert {a.category for a in CATALOG} == {
        "Sorting & searching",
        "DP, recursion, backtracking",
        "Graphs",
        "Trees & data structures",
    }


def _entry(**overrides):
    base = {
        "id": "x",
        "name": "X",
        "category": "c",
        "view": "array",
        "time": {"best": "O(1)", "average": "O(1)", "worst": "O(1)"},
        "space": "O(1)",
        "note": "n",
        "var_hints": [],
    }
    base.update(overrides)
    return base


def test_duplicate_ids_are_rejected(tmp_path):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps([_entry(), _entry()]), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_catalog(path)


@pytest.mark.parametrize(
    "bad",
    [
        _entry(view="chart"),
        _entry(time={"best": "O(1)"}),
        _entry(unknown_field=1),
        {"id": "x"},
    ],
)
def test_malformed_entries_are_rejected(tmp_path, bad):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps([bad]), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_catalog(path)
