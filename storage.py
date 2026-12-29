"""Atomic JSON storage under data/ for cog state (gitignored runtime data)."""

from __future__ import annotations

import copy
import json
import os
from typing import Any, Callable

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def path_for(name: str) -> str:
    filename = name if name.endswith(".json") else f"{name}.json"
    return os.path.join(DATA_DIR, filename)


def load_json(name: str, default: Any = None) -> Any:
    """Load a JSON file from data/. Returns a deep copy of default when missing/invalid."""
    path = path_for(name)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        if callable(default):
            return default()
        return copy.deepcopy(default)


def save_json(name: str, data: Any) -> None:
    """Atomically write JSON to data/<name>.json (tmp file + os.replace)."""
    os.makedirs(DATA_DIR, exist_ok=True)
    path = path_for(name)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def update_json(name: str, updater: Callable[[Any], Any], default: Any = None) -> Any:
    """Load, apply updater(data), save and return the updated data.

    If updater returns None the (mutated) data object is saved unchanged.
    """
    data = load_json(name, default)
    result = updater(data)
    if result is not None:
        data = result
    save_json(name, data)
    return data


def delete_file(name: str) -> None:
    try:
        os.remove(path_for(name))
    except OSError:
        pass
