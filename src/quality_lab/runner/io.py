"""Atomic local JSON writes."""
import json
import os
from pathlib import Path
import tempfile
import time


def replace_file(source, target, attempts=20):
    """Like os.replace. Windows refuses while the API reads the target: try again."""
    for attempt in range(attempts):
        try:
            return os.replace(source, target)
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.05)


def atomic_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            temp = f.name
            json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n"); f.flush(); os.fsync(f.fileno())
        replace_file(temp, path)
    finally:
        if temp and os.path.exists(temp): os.unlink(temp)
