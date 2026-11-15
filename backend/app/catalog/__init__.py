"""The algorithm catalog: reference metadata and a runnable example for each algorithm."""

import json
from pathlib import Path

from ..models import Algorithm

CATALOG_PATH = Path(__file__).with_name("algorithms.json")

# An entry's example is examples/<id>.py unless listed here. Fibonacci has a
# memoized and a tabulated program; tabulation fills the dp table the entry's
# table view shows.
EXAMPLE_STEM = {"fibonacci": "fibonacci_tabulation", "knapsack_01": "knapsack"}


def load_catalog(path: Path = CATALOG_PATH) -> list[Algorithm]:
    """Read and validate the catalog. Raises on a malformed file or duplicate ids.

    Each entry gets its example program from the `examples` folder next to the
    catalog file. An entry without one keeps an empty example.
    """
    entries = [Algorithm.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]
    ids = [entry.id for entry in entries]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"duplicate algorithm ids in catalog: {duplicates}")
    examples = path.parent / "examples"
    for entry in entries:
        file = examples / f"{EXAMPLE_STEM.get(entry.id, entry.id)}.py"
        if file.is_file():
            entry.example = file.read_text(encoding="utf-8")
    return entries


# Loaded at import so a broken catalog stops the server at startup.
CATALOG = load_catalog()
