import json
from collections import defaultdict, deque

import pytest

from app.tracer.serialize import (
    MAX_ITEMS,
    MAX_STR,
    diff_lists,
    serialize,
    snapshot_vars,
    to_json,
)


class TreeNode:
    def __init__(self, val, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right
        self._hidden = "private"


class ListNode:
    __slots__ = ("val", "next")

    def __init__(self, val, next=None):
        self.val = val
        self.next = next


def test_primitives_pass_through():
    assert serialize(5) == 5
    assert serialize(True) is True
    assert serialize(None) is None
    assert serialize("hi") == "hi"


def test_float_keeps_python_repr():
    assert serialize(1.0) == {"t": "num", "v": "1.0"}
    assert serialize(float("inf")) == {"t": "num", "v": "inf"}
    assert serialize(float("nan")) == {"t": "num", "v": "nan"}


def test_big_int_is_exact_text():
    assert serialize(10**18) == {"t": "num", "v": "1000000000000000000"}


def test_huge_int_does_not_raise():
    out = serialize(10**5000)
    assert out["t"] == "num"


def test_list_and_tuple_and_set():
    assert serialize([1, 2, 3]) == {"t": "list", "v": [1, 2, 3], "len": 3}
    assert serialize((1, "a")) == {"t": "tuple", "v": [1, "a"], "len": 2}
    assert serialize({3, 1, 2}) == {"t": "set", "v": [1, 2, 3], "len": 3}
    assert serialize(deque([1, 2]))["t"] == "deque"


def test_2d_list():
    out = serialize([[0, 1], [2, 3]])
    assert out["v"][1] == {"t": "list", "v": [2, 3], "len": 2}


def test_dict_keeps_non_string_keys():
    out = serialize({(0, 1): "a", 2: [5]})
    assert out["t"] == "dict"
    assert out["cls"] == "dict"
    assert out["len"] == 2
    assert out["v"][0] == [{"t": "tuple", "v": [0, 1], "len": 2}, "a"]
    assert out["v"][1] == [2, {"t": "list", "v": [5], "len": 1}]


def test_dict_subclass_reports_class():
    d = defaultdict(list)
    d["a"].append(1)
    assert serialize(d)["cls"] == "defaultdict"


def test_long_string_is_truncated():
    out = serialize("x" * 500)
    assert out == "x" * MAX_STR + "…"


def test_long_list_is_capped_and_reports_real_length():
    out = serialize(list(range(500)))
    assert len(out["v"]) == MAX_ITEMS
    assert out["len"] == 500


def test_depth_is_capped_at_three_levels():
    out = serialize([[[[[1]]]]])
    level3 = out["v"][0]["v"][0]
    assert level3["t"] == "list"
    assert level3["v"][0] == {"t": "more", "cls": "list"}


def test_tree_node_renders_class_and_public_attributes():
    root = TreeNode(1, TreeNode(2), TreeNode(3))
    out = serialize(root)
    assert out["t"] == "obj"
    assert out["cls"] == "TreeNode"
    assert set(out["v"]) == {"val", "left", "right"}
    assert out["v"]["left"]["cls"] == "TreeNode"
    assert out["v"]["left"]["v"]["val"] == 2
    assert out["v"]["right"]["v"]["left"] is None


def test_slots_object_renders_attributes():
    out = serialize(ListNode(1, ListNode(2)))
    assert out["v"]["val"] == 1
    assert out["v"]["next"]["v"]["val"] == 2


def _chain_length(node):
    length = 0
    while isinstance(node, dict) and node.get("t") == "obj":
        length += 1
        node = node["v"]["next"]
    return length, node


def test_linked_objects_nest_deeper_than_containers():
    head = None
    for val in range(10, 0, -1):
        head = ListNode(val, head)
    length, tail = _chain_length(serialize(head))
    assert length == 10
    assert tail is None


def test_linked_object_chain_is_capped():
    head = None
    for val in range(40):
        head = ListNode(val, head)
    length, tail = _chain_length(serialize(head))
    assert length == 16
    assert tail == {"t": "more", "cls": "ListNode"}


def test_objects_per_snapshot_are_capped():
    def build(depth):
        return None if depth == 0 else TreeNode(depth, build(depth - 1), build(depth - 1))

    def count(node):
        if not isinstance(node, dict) or node.get("t") != "obj":
            return 0
        return 1 + count(node["v"]["left"]) + count(node["v"]["right"])

    assert count(serialize(build(10))) == 300  # 1023 nodes in the tree
    assert count(serialize(build(6))) == 63  # the cap is per snapshot, not cumulative


def test_cycle_is_marked_not_followed():
    a = ListNode(1)
    a.next = a
    assert serialize(a)["v"]["next"] == {"t": "cycle", "cls": "ListNode"}

    lst = [1]
    lst.append(lst)
    assert serialize(lst)["v"][1] == {"t": "cycle", "cls": "list"}


def test_object_without_attributes_uses_repr():
    assert serialize(range(3)) == {"t": "ref", "cls": "range", "repr": "range(0, 3)"}


def test_broken_repr_does_not_raise():
    class Bad:
        __slots__ = ()

        def __repr__(self):
            raise RuntimeError("boom")

    assert serialize(Bad())["repr"] == "<unprintable>"


def test_snapshot_vars_skips_modules_functions_classes_and_dunders():
    import math

    def helper():
        pass

    items = {
        "__name__": "__main__",
        "math": math,
        "helper": helper,
        "TreeNode": TreeNode,
        "len_fn": len,
        ".0": iter([]),
        "n": 3,
        "arr": [1],
    }.items()
    assert snapshot_vars(items) == {"n": 3, "arr": {"t": "list", "v": [1], "len": 1}}


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        7,
        -3,
        "quote \" slash \\ tab \t snowman ☃",
        1.5,
        10**20,
        [],
        [1, 2, 3],
        [True, False, 1, 0],
        [False] * 3,
        [1, "a", None, 2.5],
        [[0, 1], [2, 3]],
        (1, (2, 3)),
        {"a": [1, 2], (0, 1): {"x": None}},
        {3, 1, 2},
        TreeNode(1, TreeNode(2), None),
        range(3),
    ],
)
def test_to_json_matches_json_dumps(value):
    snapshot = serialize(value)
    assert json.loads(to_json(snapshot)) == json.loads(json.dumps(snapshot))


def test_to_json_keeps_bools_apart_from_ints():
    assert to_json([1, 0]) == "[1,0]"
    assert to_json([True, False]) == "[true,false]"
    assert to_json([1, True]) == "[1,true]"


def test_diff_lists_reports_changed_indices():
    paths, writes = diff_lists(serialize([3, 1, 2]), serialize([1, 3, 2]))
    assert paths == [[0], [1]]
    assert writes == 2


def test_diff_lists_no_change():
    assert diff_lists(serialize([1, 2]), serialize([1, 2])) == ([], 0)


def test_diff_lists_append_and_pop():
    paths, writes = diff_lists(serialize([1]), serialize([1, 2, 3]))
    assert paths == [[1], [2]]
    assert writes == 2

    paths, writes = diff_lists(serialize([1, 2, 3]), serialize([1, 2]))
    assert paths == []
    assert writes == 1


def test_diff_lists_2d_reports_cell_paths():
    before = serialize([[0, 0, 0], [0, 0, 0]])
    after = serialize([[0, 0, 0], [0, 0, 5]])
    paths, writes = diff_lists(before, after)
    assert paths == [[1, 2]]
    assert writes == 1
