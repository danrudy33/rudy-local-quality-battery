"""Offline strict JSON grader: grade(task_name, visible_text) -> four bools.

The caller supplies final visible answer TEXT, never raw model reasoning.
Unknown task names are configuration errors (ValueError). Invalid answer data
receives four False values; valid data receives independent exact-field checks.
No eval/exec, markdown extraction, coercion, code execution or network access.
"""
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("_fresh_private_reference", Path(__file__).with_name("solution.py"))
_reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_reference)
CHECKS = _reference.CHECKS
TASKS = _reference.TASKS
MAX_CHARS = 65536
MAX_INTEGER = 10**12


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_number(_):
    raise ValueError("non-integer number")


def _integer(value, minimum=0):
    return type(value) is int and minimum <= value <= MAX_INTEGER


def _string(value):
    return type(value) is str and 0 < len(value) <= 2000


def _object(value, fields):
    return type(value) is dict and set(value) == set(fields)


def _strings(value):
    return (type(value) is list and len(value) <= 100
            and all(_string(s) for s in value) and len(set(value)) == len(value))


def _counts(value):
    return (type(value) is dict and len(value) <= 100
            and all(_string(k) and _integer(v) for k, v in value.items()))


def _rows(value, fields, unique_key, strings=(), numbers=()):
    if type(value) is not list or len(value) > 100:
        return False
    seen = set()
    for row in value:
        if not _object(row, fields):
            return False
        if not all(_string(row[k]) for k in strings):
            return False
        if not all(_integer(row[k]) for k in numbers):
            return False
        key = row[unique_key]
        if not _string(key) or key in seen:
            return False
        seen.add(key)
    return True


def _valid(task, o):
    if not _object(o, CHECKS[task]):
        return False
    if task == "parcels":
        boxes = o["boxes"]
        if type(boxes) is not list or len(boxes) > 100:
            return False
        names = []
        for box in boxes:
            if not _object(box, ("service", "parcels", "grams", "cents")):
                return False
            if not (_string(box["service"]) and _strings(box["parcels"])
                    and box["parcels"] and _integer(box["grams"]) and _integer(box["cents"])):
                return False
            names.extend(box["parcels"])
        return (len(names) == len(set(names)) and _integer(o["total_cents"])
                and _string(o["latest_arrival"]) and _integer(o["slack_minutes"]))
    if task == "repairkits":
        return (_strings(o["selected"]) and _integer(o["count"]) and _integer(o["priority_sum"])
                and _object(o["remaining"], ("patches", "valves", "cables", "pumps", "locks"))
                and _counts(o["remaining"]))
    if task == "meterbill":
        return (_rows(o["intervals"], ("start_utc", "import_wh", "export_wh"), "start_utc",
                      strings=("start_utc",), numbers=("import_wh", "export_wh"))
                and all(_integer(o[k]) for k in ("import_wh", "export_wh", "due_cents")))
    if task == "captions":
        if not (_rows(o["cues"], ("label", "start_ms", "end_ms", "text"), "label",
                      strings=("label", "text"), numbers=("start_ms", "end_ms"))
                and _strings(o["dropped"]) and _integer(o["duration_ms"])):
            return False
        pairs = o["overlaps"]
        if type(pairs) is not list or len(pairs) > 100:
            return False
        if not all(type(p) is list and len(p) == 2 and _strings(p) for p in pairs):
            return False
        # Reverse-order duplicates are duplicates too, not two separate pairs.
        return len({tuple(sorted(p)) for p in pairs}) == len(pairs)
    if task == "pantry":
        if not (_rows(o["shipments"], ("destination", "boxes", "rice_boxes", "used"), "destination",
                      strings=("destination",), numbers=("boxes", "rice_boxes"))
                and _counts(o["remaining"]) and _object(o["unfilled"], ("South", "West", "North"))
                and _counts(o["unfilled"]) and _strings(o["blocked"])):
            return False
        return all(_counts(r["used"]) and all(v > 0 for v in r["used"].values()) for r in o["shipments"])
    if task == "permissions":
        if not (_string(o["decision"]) and _strings(o["allowed"])
                and _rows(o["denied"], ("use", "reason"), "use", strings=("use", "reason"))
                and _rows(o["unknown"], ("use", "missing"), "use", strings=("use", "missing"))):
            return False
        uses = o["allowed"] + [r["use"] for r in o["denied"]] + [r["use"] for r in o["unknown"]]
        return len(uses) == len(set(uses))
    raise AssertionError("unhandled task")


def grade(task, visible):
    """Check exactly four named fields; malformed outputs fail all four."""
    if type(task) is not str or task not in CHECKS:
        raise ValueError("unknown task")
    failed = dict.fromkeys(CHECKS[task], False)
    if type(visible) is not str or len(visible) > MAX_CHARS:
        return failed
    try:
        obj = json.loads(visible, object_pairs_hook=_unique_object,
                         parse_float=_reject_number, parse_constant=_reject_number)
        if not _valid(task, obj):
            return failed
    except (ValueError, TypeError, RecursionError, OverflowError):
        return failed
    expected = _reference.solve(task)
    return {field: bool(obj[field] == expected[field]) for field in CHECKS[task]}
