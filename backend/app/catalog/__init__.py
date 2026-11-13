"""The algorithm catalog: reference metadata shown when the user selects an algorithm."""

import json
from pathlib import Path

from ..models import Algorithm

CATALOG_PATH = Path(__file__).with_name("algorithms.json")


def load_catalog(path: Path = CATALOG_PATH) -> list[Algorithm]:
    """Read and validate the catalog. Raises on a malformed file or duplicate ids."""
    entries = [Algorithm.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]
    ids = [entry.id for entry in entries]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"duplicate algorithm ids in catalog: {duplicates}")
    return entries


# Loaded at import so a broken catalog stops the server at startup.
CATALOG = load_catalog()
