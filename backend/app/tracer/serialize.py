"""Size-capped, JSON-safe snapshots of Python values.

Standard library only: this module is imported inside the sandboxed child
process as a top-level module, and by the tests as part of the package.

Wire format
    None, bool, small int, str      -> the JSON value itself
    float, int beyond 2**53         -> {"t": "num", "v": "<python repr>"}
    list / tuple / set / deque      -> {"t": kind, "v": [...], "len": n}
    dict                            -> {"t": "dict", "cls": name, "v": [[k, v], ...], "len": n}
    object with attributes          -> {"t": "obj", "cls": name, "v": {attr: value}}
    anything else                   -> {"t": "ref", "cls": name, "repr": "..."}
    nesting beyond the caps         -> {"t": "more", "cls": name}
    reference back to an ancestor   -> {"t": "cycle", "cls": name}
"""

import types
from collections import deque
from itertools import islice
from json.encoder import encode_basestring_ascii as _json_str

MAX_DEPTH = 3
# Linked objects (tree nodes, list nodes) may nest deeper than containers, or a
# tree would be cut at three levels. Both the chain length and the number of
# objects in one snapshot are bounded.
MAX_OBJECT_DEPTH = 16
MAX_OBJECTS = 300
_objects_left = [MAX_OBJECTS]
MAX_ITEMS = 200
MAX_STR = 200
MAX_SAFE_INT = 2**53 - 1
MIN_SAFE_INT = -MAX_SAFE_INT  # a constant: negating per element would allocate

_SKIP_TYPES = (
    types.ModuleType,
    types.FunctionType,
    types.BuiltinFunctionType,
    types.MethodType,
    type,
)
_INF = float("inf")


def _clip(text):
    return text if len(text) <= MAX_STR else text[:MAX_STR] + "…"


def _safe_repr(value):
    try:
        return _clip(repr(value))
    except Exception:
        return "<unprintable>"


def _int(value):
    if MIN_SAFE_INT <= value <= MAX_SAFE_INT:
        return value
    try:
        text = str(value)
    except ValueError:  # beyond the interpreter's int-to-str digit limit
        text = "<int with %d bits>" % value.bit_length()
    return {"t": "num", "v": _clip(text)}


def _public_attrs(value):
    """Public instance attributes as (name, value) pairs, or None if there are none to show."""
    found = False
    pairs = []
    try:
        instance_dict = object.__getattribute__(value, "__dict__")
    except AttributeError:
        instance_dict = None
    if isinstance(instance_dict, dict):
        found = True
        pairs.extend(instance_dict.items())
    for klass in type(value).__mro__:
        slots = klass.__dict__.get("__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            try:
                pairs.append((name, getattr(value, name)))
                found = True
            except AttributeError:
                continue
    if not found:
        return None
    return [(k, v) for k, v in pairs if isinstance(k, str) and not k.startswith("_")][:MAX_ITEMS]


def serialize(value, depth=0, _ancestors=None):
    kind = type(value)
    if value is None or kind is bool:
        return value
    if kind is int:
        return _int(value)
    if kind is str:
        return _clip(value)
    if kind is float:
        return {"t": "num", "v": repr(value)}
    if isinstance(value, bool):
        return bool(value)
    if isinstance(value, int):
        return _int(int(value))
    if isinstance(value, float):
        return {"t": "num", "v": repr(float(value))}
    if isinstance(value, str):
        return _clip(str.__str__(value))

    cls = kind.__name__
    if isinstance(value, _SKIP_TYPES):
        return {"t": "ref", "cls": cls, "repr": _clip(getattr(value, "__name__", cls))}

    is_dict = isinstance(value, dict)
    if isinstance(value, list):
        seq_kind = "list"
    elif isinstance(value, tuple):
        seq_kind = "tuple"
    elif isinstance(value, (set, frozenset)):
        seq_kind = "set"
    elif isinstance(value, deque):
        seq_kind = "deque"
    else:
        seq_kind = None

    attrs = None
    if not is_dict and seq_kind is None:
        attrs = _public_attrs(value)
        if attrs is None:
            return {"t": "ref", "cls": cls, "repr": _safe_repr(value)}

    if _ancestors is None:
        _ancestors = set()
        _objects_left[0] = MAX_OBJECTS
    oid = id(value)
    if oid in _ancestors:
        return {"t": "cycle", "cls": cls}
    if depth >= MAX_DEPTH:
        return {"t": "more", "cls": cls}
    if attrs is not None:
        if len(_ancestors) >= MAX_OBJECT_DEPTH or _objects_left[0] <= 0:
            return {"t": "more", "cls": cls}
        _objects_left[0] -= 1

    _ancestors.add(oid)
    try:
        nxt = depth + 1
        if is_dict:
            pairs = [
                [serialize(k, nxt, _ancestors), serialize(v, nxt, _ancestors)]
                for k, v in islice(value.items(), MAX_ITEMS)
            ]
            return {"t": "dict", "cls": cls, "v": pairs, "len": len(value)}
        if seq_kind is not None:
            if seq_kind in ("list", "tuple"):
                items = value[:MAX_ITEMS]
            elif seq_kind == "set":
                try:
                    items = sorted(value)[:MAX_ITEMS]
                except TypeError:
                    items = list(islice(value, MAX_ITEMS))
            else:
                items = list(islice(value, MAX_ITEMS))
            out = [
                x
                if type(x) is int and MIN_SAFE_INT <= x <= MAX_SAFE_INT
                else serialize(x, nxt, _ancestors)
                for x in items
            ]
            return {"t": seq_kind, "v": out, "len": len(value)}
        # An object's attributes stay at the object's own depth, so a chain of
        # nodes is limited by MAX_OBJECT_DEPTH, not by the container depth.
        return {
            "t": "obj",
            "cls": cls,
            "v": {name: serialize(v, depth, _ancestors) for name, v in attrs},
        }
    finally:
        _ancestors.discard(oid)


class _IntText(dict):
    """int -> its decimal text, remembered so repeated values allocate nothing."""

    def __missing__(self, key):
        text = str(key)
        if len(self) < 65536:
            self[key] = text
        return text


_INT_TEXT = _IntText()


def to_json(node):
    """JSON text for a serialized value.

    Equivalent to json.dumps for the wire format, but allocation-light: the
    tracer runs under tracemalloc, where json.dumps' temporary string per
    number makes encoding a list about 20 times slower.
    """
    kind = type(node)
    if kind is int:
        return _INT_TEXT[node]
    if kind is str:
        return _json_str(node)
    if node is None:
        return "null"
    if node is True:
        return "true"
    if node is False:
        return "false"
    if kind is list:
        if not node:
            return "[]"
        kinds = set(map(type, node))
        if len(kinds) == 1 and int in kinds:
            return "[" + ",".join(map(_INT_TEXT.__getitem__, node)) + "]"
        return "[" + ",".join([to_json(x) for x in node]) + "]"
    return "{" + ",".join([_json_str(k) + ":" + to_json(v) for k, v in node.items()]) + "}"


def skip_var(name, value):
    """True for names that are noise in a variables view."""
    if not isinstance(name, str) or name.startswith("."):
        return True
    if name.startswith("__") and name.endswith("__"):
        return True
    return isinstance(value, _SKIP_TYPES)


def snapshot_vars(items):
    out = {}
    for name, value in items:
        if skip_var(name, value):
            continue
        out[name] = serialize(value)
        if len(out) >= MAX_ITEMS:
            break
    return out


def _is_list(node):
    return type(node) is dict and node.get("t") == "list"


def diff_lists(prev, cur, _nested=True):
    """Compare two serialized lists.

    Returns (paths, writes). Each path is [i] for a changed element, or [i, j]
    for a changed cell of a list of lists. `writes` also counts elements added
    or removed, including ones beyond the visible cap.
    """
    pv, cv = prev["v"], cur["v"]
    length_delta = abs(cur["len"] - prev["len"])
    if length_delta == 0 and pv == cv:
        return [], 0
    paths = []
    common = min(len(pv), len(cv))
    for i in range(common):
        a, b = pv[i], cv[i]
        if a == b:
            continue
        if _nested and _is_list(a) and _is_list(b):
            sub_paths, sub_writes = diff_lists(a, b, _nested=False)
            paths.extend([i] + p for p in sub_paths)
            length_delta += sub_writes - len(sub_paths)
        else:
            paths.append([i])
    changed = len(paths)
    paths.extend([i] for i in range(common, len(cv)))
    return paths, changed + length_delta
