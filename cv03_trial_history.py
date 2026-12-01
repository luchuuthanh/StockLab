"""Persist trial scan snapshots; caller owns scheduling and Git publication."""
import json
import os
import tempfile
from pathlib import Path
from datetime import date

def save_session(root, session, records, errors, expected_symbols):
    if date.fromisoformat(session).isoformat() != session:
        raise ValueError("Invalid session")
    expected = set(expected_symbols)
    if not expected or set(records) & set(errors) or set(records) | set(errors) != expected:
        raise ValueError("Incomplete or overlapping scan coverage")
    payload = {"session": session, "expected": sorted(expected),
               "records": records, "errors": errors}
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / (session + ".json")
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False)
    if path.exists():
        if path.read_text(encoding="utf-8") == data:
            return path
        raise ValueError("Session already recorded; preserve original snapshot")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as f:
        temp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path
