"""Reject ambiguous input before it can affect calculations or review."""
import json


def _unique(items):
    data = {}
    for key, value in items:
        if key in data:
            raise ValueError("duplicate JSON key")
        data[key] = value
    return data


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
