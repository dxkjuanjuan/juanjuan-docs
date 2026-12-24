"""Reject ambiguous input before it can affect calculations or review."""
import json


def _unique(items):
    data = {}
    for key, value in items:
        if key in data:
            raise ValueError("duplicate JSON key")
        data[key] = value
    return data


def parse_json(text, *, parse_float=float):
    return json.loads(text, object_pairs_hook=_unique, parse_float=parse_float)


def read_json(path):
    return parse_json(path.read_text(encoding="utf-8-sig"))
