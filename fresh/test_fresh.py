"""Author CPU tests only, not independent validation or model evaluation.

Run with /Library/Developer/CommandLineTools/usr/bin/python3 -ISB PATH/test_fresh.py
By default the script writes nothing. Add --report to retain the complete
receipt as TEST-RESULTS.json in this script's own directory. Stdout is concise.
"""
import ast
import copy
from decimal import Decimal, ROUND_HALF_UP
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def no_external_actions(event, args):
    if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "ctypes.dlopen"):
        raise RuntimeError("offline test forbids external/native actions")


sys.addaudithook(no_external_actions)


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reference = load("fresh_test_reference", "solution.py")
grader = load("fresh_test_grader", "grade.py")

# Manually retained author regression fixtures, not model answers and not an
# independent review. They make unintended changes in the calculator visible.
EXPECTED = {
    "parcels": {
        "boxes": [
            {"service": "Economy", "parcels": ["Cedar", "Elm", "Fern"], "grams": 1750, "cents": 710},
            {"service": "Express", "parcels": ["Birch", "Dune"], "grams": 890, "cents": 740}],
        "total_cents": 1450, "latest_arrival": "2031-04-21T16:00+02:00", "slack_minutes": 120},
    "repairkits": {
        "selected": ["Alder", "Beacon", "Drift", "Flint", "Grove"], "count": 5, "priority_sum": 41,
        "remaining": {"patches": 0, "valves": 0, "cables": 0, "pumps": 0, "locks": 0}},
    "meterbill": {
        "intervals": [
            {"start_utc": "2031-04-18T20:00Z", "import_wh": 1250, "export_wh": 150},
            {"start_utc": "2031-04-18T21:00Z", "import_wh": 2500, "export_wh": 0},
            {"start_utc": "2031-04-18T22:00Z", "import_wh": 1250, "export_wh": 90},
            {"start_utc": "2031-04-18T23:00Z", "import_wh": 1500, "export_wh": 80},
            {"start_utc": "2031-04-19T00:00Z", "import_wh": 1000, "export_wh": 80},
            {"start_utc": "2031-04-19T01:00Z", "import_wh": 1400, "export_wh": 150}],
        "import_wh": 8900, "export_wh": 550, "due_cents": 211},
    "captions": {
        "cues": [
            {"label": "opening.1", "start_ms": 520, "end_ms": 1920, "text": "Welcome to the paper workshop."},
            {"label": "tools.1", "start_ms": 3520, "end_ms": 4120, "text": "Fold along the blue guide."},
            {"label": "tools.2", "start_ms": 4120, "end_ms": 4600, "text": "Fold along the blue guide."},
            {"label": "safety.2", "start_ms": 4760, "end_ms": 5720, "text": "Keep the crease flat."},
            {"label": "detail.2", "start_ms": 5400, "end_ms": 6680, "text": "Turn the sheet once."},
            {"label": "ending.2", "start_ms": 9880, "end_ms": 10520, "text": "Your folded bird is ready."}],
        "dropped": ["aside", "flash", "note", "tail"], "duration_ms": 5360,
        "overlaps": [["detail.2", "safety.2"]]},
    "pantry": {
        "shipments": [
            {"destination": "South", "boxes": 5, "rice_boxes": 0,
             "used": {"Birch": 10, "Dawn": 5, "Fern": 5}},
            {"destination": "West", "boxes": 2, "rice_boxes": 1,
             "used": {"Birch": 2, "Cobalt": 2, "Fern": 2, "Grove": 1}},
            {"destination": "North", "boxes": 4, "rice_boxes": 0,
             "used": {"Amber": 8, "Cobalt": 4, "Elm": 4}}],
        "remaining": {"Amber": 6, "Birch": 0, "Cobalt": 3, "Dawn": 0, "Elm": 4, "Fern": 0,
                      "Grove": 2, "Hazel": 6, "Juniper": 2},
        "unfilled": {"South": 0, "West": 2, "North": 1}, "blocked": ["Hazel", "Juniper"]},
    "permissions": {
        "decision": "HOLD", "allowed": ["Arch:web"],
        "denied": [{"use": "Arch:print", "reason": "print_cap"},
                   {"use": "Bridge:print", "reason": "print_prohibited"},
                   {"use": "Bridge:web", "reason": "territory"},
                   {"use": "Dusk:print", "reason": "expired"},
                   {"use": "Dusk:web", "reason": "expired"}],
        "unknown": [{"use": "Cove:print", "missing": "catalog_binding"},
                    {"use": "Cove:web", "missing": "catalog_binding"}]},
}

PASSED = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    if name in PASSED:
        raise AssertionError("duplicate test label: " + name)
    PASSED.append(name)


def encode(obj):
    return json.dumps(obj, allow_nan=False)


def all_false(task, value):
    verdict = grader.grade(task, value)
    return (tuple(verdict) == reference.CHECKS[task] and len(verdict) == 4
            and all(type(v) is bool and v is False for v in verdict.values()))


def leaves(obj, prefix=()):
    if type(obj) is dict:
        for key, value in obj.items():
            yield from leaves(value, prefix + (key,))
    elif type(obj) is list:
        for i, value in enumerate(obj):
            yield from leaves(value, prefix + (i,))
    else:
        yield prefix, obj


def replace(obj, path, value):
    obj = copy.deepcopy(obj)
    cur = obj
    for key in path[:-1]:
        cur = cur[key]
    cur[path[-1]] = value
    return obj


def field_mutation(value):
    if type(value) is int:
        return value + 1
    if type(value) is str:
        return value + "wrong"
    if type(value) is list:
        return []
    if type(value) is dict:
        value = copy.deepcopy(value)
        key = next(iter(value))
        value[key] += 1
        return value
    raise AssertionError("unhandled mutation")


def plausible_wrong(task, obj):
    o = copy.deepcopy(obj)
    if task == "parcels":
        for box in o["boxes"]:
            box["service"] = "Saver"
        o.update(total_cents=1050, latest_arrival="2031-04-21T13:00+02:00", slack_minutes=300)
    elif task == "repairkits":
        o.update(selected=["Alder", "Beacon", "Cove", "Drift", "Ember", "Haze"], count=6,
                 priority_sum=45, remaining={"patches": 1, "valves": 1, "cables": 1, "pumps": 1, "locks": 1})
    elif task == "meterbill":
        o["intervals"][2]["import_wh"] = 500
        o.update(import_wh=8150, export_wh=350, due_cents=200)
    elif task == "captions":
        o["cues"][3]["end_ms"] = 5400
        o.update(dropped=["aside", "note", "tail"], duration_ms=5040, overlaps=[])
    elif task == "pantry":
        o["shipments"][2]["boxes"] = 5
        o["remaining"]["Amber"] = 4
        o["unfilled"]["North"] = 0
        o["blocked"] = ["Juniper"]
    elif task == "permissions":
        o.update(decision="READY", allowed=[p+":"+m for p in ("Arch", "Bridge", "Cove", "Dusk")
                                           for m in ("print", "web")], denied=[], unknown=[])
    return o


def duplicate_record(task, obj):
    o = copy.deepcopy(obj)
    if task == "parcels":
        o["boxes"][1]["parcels"].append(o["boxes"][0]["parcels"][0])
    elif task == "repairkits":
        o["selected"].append(o["selected"][0])
    elif task == "meterbill":
        o["intervals"].append(o["intervals"][0])
    elif task == "captions":
        o["cues"].append(o["cues"][0])
    elif task == "pantry":
        o["shipments"].append(o["shipments"][0])
    elif task == "permissions":
        o["unknown"].append(o["unknown"][0])
    return o


def alternate_parcel_optimizer():
    # Different author algorithm: exact cover over precomputed valid boxes,
    # rather than partitions followed by service assignments.
    names = ("Birch", "Cedar", "Dune", "Elm", "Fern")
    weights = (420, 560, 350, 780, 290)
    options = []
    for mask in range(1, 32):
        ids = [i for i in range(5) if mask & (1 << i)]
        gross = 120 + sum(weights[i] for i in ids)
        if len(ids) > 3 or gross > 1800 or (2 in ids and 3 in ids):
            continue
        if (1 in ids) != (4 in ids):
            continue
        for service, base, extra in (("Economy", 350, 90), ("Express", 500, 120)):
            if service == "Economy" and 2 in ids:
                continue
            options.append((mask, service, tuple(names[i] for i in ids),
                            base + extra*((gross+499)//500)))
    def covers(left, chosen):
        if not left:
            signature = tuple(sorted((s, ns) for _, s, ns, _ in chosen))
            yield (sum(c for _, _, _, c in chosen), len(chosen), signature)
            return
        first = left & -left
        for option in options:
            mask = option[0]
            if mask & first and mask & left == mask:
                yield from covers(left ^ mask, chosen+[option])
    return min(covers(31, []))


def run():
    check("interpreter.python39_or_newer", sys.version_info[:2] >= (3, 9))
    prompts = json.loads((ROOT / "prompts.json").read_text())
    check("prompts.top_schema", set(prompts) == {"system", "items"} and type(prompts["system"]) is str)
    check("prompts.exact_six", set(prompts["items"]) == set(reference.TASKS) and len(prompts["items"]) == 6)
    check("prompts.text_only", all(type(v) is str and v for v in prompts["items"].values()))
    check("prompts.no_grading_metadata", not any(s in encode(prompts) for s in
          ('"gold"', '"rubric"', '"scores"', '"task_id"', '"expected"')))
    check("grading.exact_four_per_case", all(len(reference.CHECKS[t]) == 4 for t in reference.TASKS))
    for filename in ("solution.py", "grade.py"):
        tree = ast.parse((ROOT / filename).read_text())
        prohibited = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                      and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec", "compile")]
        check(filename+".no_model_execution", not prohibited)
        imports = {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        imports.update(alias.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import)
                       for alias in n.names)
        check(filename+".stdlib_allowlist", imports <= {"datetime", "fractions", "itertools", "importlib", "json", "pathlib"})
    check('prompts.disclosed_length', grader.MAX_CHARS == 65536 and
          'at most 65,536 Unicode code points, including whitespace.' in prompts['system'])
    for task in reference.TASKS:
        expected = EXPECTED[task]
        text = encode(expected)
        boundary = text.rjust(65536)
        check(task+'.limit.inclusive', json.loads(boundary) == expected and
              grader.grade(task, boundary) == dict.fromkeys(reference.CHECKS[task], True))
        check(task+'.limit.excess', json.loads(boundary+' ') == expected and
              all_false(task, boundary+' '))
        check(task+".reference_fixture", reference.solve(task) == expected)
        check(task+".reference_fresh", reference.solve(task) is not reference.solve(task))
        for style, wire in (("canonical", text), ("whitespace", " \n"+json.dumps(expected, indent=3)+"\n "),
                            ("key_order", json.dumps(expected, sort_keys=True))):
            verdict = grader.grade(task, wire)
            check(task+".positive."+style, tuple(verdict) == reference.CHECKS[task]
                  and all(type(v) is bool and v for v in verdict.values()))
        for field in reference.CHECKS[task]:
            changed = copy.deepcopy(expected)
            changed[field] = field_mutation(changed[field])
            verdict = grader.grade(task, encode(changed))
            check(task+".field_sensitivity."+field,
                  verdict == {k: k != field for k in reference.CHECKS[task]})
            missing = {k: v for k, v in expected.items() if k != field}
            check(task+".missing."+field, all_false(task, encode(missing)))
        check(task+".plausible_wrong", all_false(task, encode(plausible_wrong(task, expected))))
        check(task+".extra_key", all_false(task, encode(dict(expected, explanation="extra"))))
        check(task+".duplicate_record", all_false(task, encode(duplicate_record(task, expected))))
        first = next(iter(expected))
        check(task+".duplicate_top_key", all_false(task, "{"+json.dumps(first)+":null,"+text[1:]))
        nested = next((p, v) for p, v in leaves(expected) if len(p) > 1 and type(p[-1]) is str)
        needle = json.dumps(nested[0][-1])+": "+json.dumps(nested[1])
        # Each case has a nested scalar keyed by a string; duplicate it without
        # changing the final value, so ordinary json.loads would accept gold.
        check(task+".duplicate_nested_key", all_false(task, text.replace(needle, needle+", "+needle, 1)))
        for path, value in leaves(expected):
            if type(value) is int:
                for label, bad in (("bool", True), ("float", float(value)), ("numeric_string", str(value)),
                                   ("null", None), ("array", []), ("oversized_integer", 10**13)):
                    check(task+".number_type."+repr(path)+"."+label,
                          all_false(task, encode(replace(expected, path, bad))))
            elif type(value) is str:
                for label, bad in (("bool", True), ("integer", 7), ("null", None), ("object", {})):
                    check(task+".string_type."+repr(path)+"."+label,
                          all_false(task, encode(replace(expected, path, bad))))
        malformed = ("", " ", "{}", "[]", "null", "true", "0", '"text"', "{", text[:-1],
                     "```json\n"+text+"\n```", text+" trailing", text+text, "NaN", "Infinity",
                     "-Infinity", "["*1200+"]"*1200, " "*(grader.MAX_CHARS+1),
                     "__import__('os').system('DO_NOT_EXECUTE')")
        for i, wire in enumerate(malformed):
            check(task+".malformed."+str(i), all_false(task, wire))
        for i, value in enumerate((None, expected, [], 1, True, text.encode())):
            check(task+".not_text."+str(i), all_false(task, value))
        check(task+".nonfinite_nested", all_false(task, text.replace(needle, json.dumps(nested[0][-1])+": NaN", 1)))
    check("parcels.alternate_exact_cover", alternate_parcel_optimizer() ==
          (1450, 2, (("Economy", ("Cedar", "Elm", "Fern")), ("Express", ("Birch", "Dune")))))
    partitions = list(reference.partitions(("a", "b", "c", "d", "e")))
    signatures = {tuple(sorted(tuple(sorted(g)) for g in p)) for p in partitions}
    check("parcels.partition_coverage", len(partitions) == len(signatures) == 52)
    imports = (1250, 2500, 1250, 1500, 1000, 1400)
    rates = (31, 31, 12, 12, 12, 20)
    charge = sum(Decimal(w)*Decimal(r)/1000 for w, r in zip(imports, rates))
    due = charge*Decimal("0.9")-Decimal(550)*7/1000+45
    check("meterbill.decimal_crosscheck", due == Decimal("211.475") and
          int(due.quantize(Decimal("1"), rounding=ROUND_HALF_UP)) == EXPECTED["meterbill"]["due_cents"])
    check("meterbill.telescoping_import", 14500-10000+4400 == EXPECTED["meterbill"]["import_wh"])
    check("meterbill.telescoping_export", 2200-2000+350 == EXPECTED["meterbill"]["export_wh"])
    pantry = EXPECTED["pantry"]
    original = dict(Amber=14, Birch=12, Cobalt=9, Dawn=5, Elm=8, Fern=7, Grove=3, Hazel=6, Juniper=2)
    check("pantry.conservation", all(original[n] == pantry["remaining"][n]+
          sum(s["used"].get(n, 0) for s in pantry["shipments"]) for n in original))
    check("pantry.capacity", sum(s["boxes"] for s in pantry["shipments"]) == 11)
    reverse_duplicate = copy.deepcopy(EXPECTED["captions"])
    reverse_duplicate["overlaps"].append(list(reversed(reverse_duplicate["overlaps"][0])))
    check("captions.reversed_pair_duplicate", all_false("captions", encode(reverse_duplicate)))
    overlapping_status = copy.deepcopy(EXPECTED["permissions"])
    overlapping_status["allowed"].append("Cove:web")
    check("permissions.cross_status_duplicate", all_false("permissions", encode(overlapping_status)))
    for i, name in enumerate(("unknown_task", None, [], True)):
        try:
            grader.grade(name, "{}")
        except ValueError:
            check("configuration.unknown_task."+str(i), True)
        else:
            check("configuration.unknown_task."+str(i), False)
    receipt = {"status": "PASS", "tests_passed": len(PASSED), "tests_failed": 0,
               "tasks": len(reference.TASKS), "semantic_checks": sum(map(len, reference.CHECKS.values())),
               "python": sys.version.split()[0],
               "scope": "author CPU tests only; no inference or independent validation",
               "test_names": PASSED}
    if sys.argv[1:] not in ([], ["--report"]):
        raise ValueError("only optional argument is --report")
    if sys.argv[1:]:
        target = ROOT / "TEST-RESULTS.json"
        target.write_text(json.dumps(receipt, indent=2)+"\n")
        # This generated receipt is a test output, not a freeze/publication.
        check_receipt = json.loads(target.read_text())
        assert check_receipt == receipt
    summary = {k: v for k, v in receipt.items() if k != "test_names"}
    summary["report"] = str(ROOT / "TEST-RESULTS.json") if sys.argv[1:] else None
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run()
