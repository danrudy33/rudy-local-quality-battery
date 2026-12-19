"""Offline reference calculations. Never send this file to an evaluated assistant.

Stdlib Python 3.9. Pure finite calculations; no tools, network, inference or
execution of answer text. Four independent output fields are checked per task.
"""
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from itertools import combinations, product

TASKS = ("parcels", "repairkits", "meterbill", "captions", "pantry", "permissions")
CHECKS = {
    "parcels": ("boxes", "total_cents", "latest_arrival", "slack_minutes"),
    "repairkits": ("selected", "count", "priority_sum", "remaining"),
    "meterbill": ("intervals", "import_wh", "export_wh", "due_cents"),
    "captions": ("cues", "dropped", "duration_ms", "overlaps"),
    "pantry": ("shipments", "remaining", "unfilled", "blocked"),
    "permissions": ("decision", "allowed", "denied", "unknown"),
}


def instant(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def partitions(names):
    """Enumerate each unordered set partition once, with deterministic order."""
    if not names:
        yield []
        return
    head, rest = names[0], names[1:]
    for groups in partitions(rest):
        yield [(head,)] + groups
        for i in range(len(groups)):
            yield groups[:i] + [(head,) + groups[i]] + groups[i + 1:]


def solve_parcels():
    weights = {"Birch": 420, "Cedar": 610, "Dune": 350, "Elm": 780, "Fern": 290}
    weights["Cedar"] = 560
    deadlines = {n: instant("2031-04-21T18:00+02:00") for n in weights}
    deadlines.update(Dune=instant("2031-04-21T15:00+02:00"),
                     Fern=instant("2031-04-22T18:00+02:00"))
    now = instant("2031-04-18T15:20+02:00")
    services = {
        "Economy": ("2031-04-18T08:30-05:00", "2031-04-21T16:00+02:00", 350, 90),
        "Express": ("2031-04-18T14:00+00:00", "2031-04-21T12:00+02:00", 500, 120),
        "Saver": ("2031-04-18T15:00+02:00", "2031-04-21T13:00+02:00", 250, 80),
    }
    best = None
    for groups in partitions(tuple(sorted(weights))):
        if any(len(g) > 3 or 120 + sum(weights[n] for n in g) > 1800
               or {"Dune", "Elm"}.issubset(g) for g in groups):
            continue
        if not any({"Cedar", "Fern"}.issubset(g) for g in groups):
            continue
        choices = []
        for g in groups:
            choices.append([s for s, (cutoff, arrival, _, _) in services.items()
                            if now <= instant(cutoff)
                            and all(instant(arrival) <= deadlines[n] for n in g)])
        for selected in product(*choices):
            boxes = []
            arrivals = []
            slacks = []
            for g, service in zip(groups, selected):
                _, arrival, base, extra = services[service]
                grams = 120 + sum(weights[n] for n in g)
                boxes.append(dict(service=service, parcels=sorted(g), grams=grams,
                                  cents=base + extra * ((grams + 499) // 500)))
                arrivals.append(instant(arrival))
                slacks.extend(int((deadlines[n] - instant(arrival)).total_seconds()) // 60
                              for n in g)
            boxes.sort(key=lambda b: (b["service"], b["parcels"]))
            total = sum(b["cents"] for b in boxes)
            rank = (total, len(boxes), tuple((b["service"], tuple(b["parcels"])) for b in boxes))
            if best is None or rank < best[0]:
                best = (rank, dict(boxes=boxes, total_cents=total,
                                  latest_arrival=max(arrivals).isoformat(timespec="minutes"),
                                  slack_minutes=min(slacks)))
    assert best is not None
    return best[1]


def solve_repairkits():
    parts = ("patches", "valves", "cables", "pumps", "locks")
    stock = [8, 5, 4, 3, 2]
    stock[3:] = [2, 1]
    requests = {
        "Alder": ([2, 1, 0, 0, 0], 6), "Beacon": ([1, 1, 1, 0, 0], 9),
        "Cove": ([0, 0, 2, 0, 0], 7), "Drift": ([3, 0, 1, 1, 0], 10),
        "Ember": ([1, 1, 1, 0, 1], 8), "Flint": ([2, 1, 0, 1, 0], 7),
        "Grove": ([0, 1, 2, 0, 1], 9), "Haze": ([2, 0, 0, 1, 0], 5),
    }
    requests["Beacon"][0][1] = 2
    del requests["Cove"]
    names = sorted(requests)
    best = None
    for bits in product((0, 1), repeat=len(names)):
        chosen = [n for n, yes in zip(names, bits) if yes]
        used = [sum(requests[n][0][i] for n in chosen) for i in range(len(parts))]
        if any(u > s for u, s in zip(used, stock)):
            continue
        priority = sum(requests[n][1] for n in chosen)
        rank = (-len(chosen), -priority, used[0], tuple(chosen))
        if best is None or rank < best[0]:
            best = (rank, dict(selected=chosen, count=len(chosen), priority_sum=priority,
                               remaining=dict(zip(parts, [s-u for s, u in zip(stock, used)]))))
    return best[1]


METER_ROWS = (
    ("2031-04-18T20:00Z", 1, "2031-04-18T20:01Z", 10000, 2000),
    ("2031-04-18T21:00Z", 1, "2031-04-18T21:01Z", 11250, 2150),
    ("2031-04-18T22:00Z", 1, "2031-04-18T22:01Z", 13750, 2150),
    ("2031-04-18T23:00Z", 1, "2031-04-18T23:01Z", 500, 40),
    ("2031-04-19T00:00Z", 2, "2031-04-19T04:50Z", 2000, 120),
    ("2031-04-19T00:00Z", 1, "2031-04-19T04:55Z", 2200, 100),
    ("2031-04-19T00:00Z", 2, "2031-04-19T04:50Z", 2000, 120),
    ("2031-04-19T01:00Z", 1, "2031-04-19T01:01Z", 3000, 200),
    ("2031-04-19T02:00Z", 1, "2031-04-19T02:01Z", 4400, 350),
    ("2031-04-19T00:00Z", 3, "2031-04-19T05:01Z", 1800, 120),
)


def solve_meterbill():
    cutoff = instant("2031-04-19T05:00Z")
    latest = {}
    for obs, rev, received, imp, exp in METER_ROWS:
        if instant(received) <= cutoff and (obs not in latest or rev > latest[obs][0]):
            latest[obs] = (rev, imp, exp)
    stamps = sorted(latest)
    reset = instant("2031-04-18T22:30Z")
    intervals = []
    import_charge = Fraction(0)
    for a, b in zip(stamps, stamps[1:]):
        if instant(a) < reset < instant(b):
            imp = 14500 - latest[a][1] + latest[b][1]
            exp = 2200 - latest[a][2] + latest[b][2]
        else:
            imp = latest[b][1] - latest[a][1]
            exp = latest[b][2] - latest[a][2]
        assert imp >= 0 and exp >= 0
        intervals.append(dict(start_utc=a, import_wh=imp, export_wh=exp))
        hour = instant(a).astimezone(timezone(timedelta(hours=2))).hour
        rate = 31 if hour >= 22 else (12 if hour < 3 else 20)
        import_charge += Fraction(imp * rate, 1000)
    total_import = sum(row["import_wh"] for row in intervals)
    total_export = sum(row["export_wh"] for row in intervals)
    if total_import >= 8000:
        import_charge *= Fraction(9, 10)
    due = import_charge - Fraction(total_export * 7, 1000) + 45
    rounded = (2 * due.numerator + due.denominator) // (2 * due.denominator)
    return dict(intervals=intervals, import_wh=total_import, export_wh=total_export,
                due_cents=rounded)


CAPTION_ROWS = (
    ("opening", 1, 400, 1800, "Welcome to the paper workshop."),
    ("tools", 2, 3400, 6600, "Fold along the blue guide."),
    ("safety", 2, 6800, 8000, "Keep the crease flat."),
    ("detail", 1, 7600, 9200, "Turn the sheet once."),
    ("aside", 1, 4500, 5500, "Set aside the spare sheet."),
    ("ending", 1, 13200, 14500, "Your folded bird is ready."),
    ("flash", 1, 6100, 6500, "Next."),
    ("tail", 1, 14100, 14800, "Thanks for watching."),
    ("tools", 1, 3000, 5000, "Fold on the red guide."),
    ("safety", 1, 6500, 7800, "Keep the ruler flat."),
    ("ending", 1, 13200, 14500, "Your folded bird is ready."),
    ("note", 1, 1000, 2000, "Bring scissors."),
    ("note", 2, None, None, "-"),
)


def solve_captions():
    latest = {}
    for row in CAPTION_ROWS:
        name, rev = row[:2]
        if name not in latest or rev > latest[name][1]:
            latest[name] = row
    cues = []
    for name, (_, _, start, end, text) in latest.items():
        if start is None:
            continue
        for segment, low, high, speed in ((1, 0, 4000, Fraction(1)),
                                           (2, 6000, 14000, Fraction(4, 5))):
            a, b = max(start, low), min(end, high)
            if b <= a:
                continue
            origin = 120 if segment == 1 else 4120
            ma, mb = origin + (a-low)*speed, origin + (b-low)*speed
            assert ma.denominator == mb.denominator == 1
            if mb-ma >= 400:
                cues.append(dict(label=name + "." + str(segment), start_ms=int(ma),
                                 end_ms=int(mb), text=text))
    cues.sort(key=lambda c: (c["start_ms"], c["end_ms"], c["label"]))
    surviving = {c["label"].rsplit(".", 1)[0] for c in cues}
    overlaps = sorted(sorted((a["label"], b["label"])) for a, b in combinations(cues, 2)
                      if max(a["start_ms"], b["start_ms"]) < min(a["end_ms"], b["end_ms"]))
    return dict(cues=cues, dropped=sorted(set(latest)-surviving),
                duration_ms=sum(c["end_ms"]-c["start_ms"] for c in cues), overlaps=overlaps)


def solve_pantry():
    rows = (
        ("Amber", "oats", 14, "2031-04-20"), ("Birch", "oats", 12, "2031-04-25"),
        ("Cobalt", "beans", 9, "2031-04-21"), ("Dawn", "beans", 7, "2031-04-24"),
        ("Elm", "fruit", 8, "2031-04-20"), ("Fern", "fruit", 10, "2031-04-26"),
        ("Grove", "rice", 5, "2031-04-25"), ("Hazel", "oats", 6, "2031-04-17"),
        ("Juniper", "beans", 2, "2031-04-26"), ("Kestrel", "fruit", 4, "2031-04-25"),
    )
    lots = {name: dict(food=food, units=units, best=datetime.fromisoformat(best).date(),
                       quarantine=False) for name, food, units, best in rows}
    for name, units in (("Dawn", 5), ("Fern", 7), ("Grove", 3)):
        lots[name]["units"] = units
    lots["Juniper"]["quarantine"] = True
    del lots["Kestrel"]
    destinations = (("South", 5, "2031-04-20"), ("West", 4, "2031-04-19"),
                    ("North", 5, "2031-04-18"))
    remaining = {n: lot["units"] for n, lot in lots.items()}
    shipments, unfilled, space = [], {}, 11
    for destination, requested, day in destinations:
        threshold = datetime.fromisoformat(day).date() + timedelta(days=2)
        eligible = [n for n in lots if not lots[n]["quarantine"] and lots[n]["best"] >= threshold]
        eligible.sort(key=lambda n: (lots[n]["best"], n))
        def available(food):
            return sum(remaining[n] for n in eligible if lots[n]["food"] == food)
        used = {}
        boxes = rice_boxes = 0
        while boxes < requested and space:
            grain = "oats" if available("oats") >= 2 else "rice"
            need = {grain: 2 if grain == "oats" else 1, "beans": 1, "fruit": 1}
            if any(available(food) < units for food, units in need.items()):
                break
            for food, units in need.items():
                for name in eligible:
                    if lots[name]["food"] != food:
                        continue
                    taken = min(units, remaining[name])
                    if taken:
                        remaining[name] -= taken
                        used[name] = used.get(name, 0) + taken
                        units -= taken
                    if not units:
                        break
            boxes += 1
            rice_boxes += int(grain == "rice")
            space -= 1
        shipments.append(dict(destination=destination, boxes=boxes, rice_boxes=rice_boxes,
                              used=dict(sorted(used.items()))))
        unfilled[destination] = requested - boxes
    thresholds = [datetime.fromisoformat(d).date()+timedelta(days=2) for _, _, d in destinations]
    blocked = sorted(n for n, lot in lots.items() if lot["quarantine"]
                     or all(lot["best"] < t for t in thresholds))
    return dict(shipments=shipments, remaining=dict(sorted(remaining.items())),
                unfilled=unfilled, blocked=blocked)


def solve_permissions():
    now = instant("2031-04-21T09:00+02:00")
    photos = {"Arch": "arch-31", "Bridge": "bridge-08", "Cove": "cove-14", "Dusk": "dusk-22"}
    def record(photo, key, rev, territory, cap, crop, expiry, print_ok=True):
        return dict(photo=photo, key=key, rev=rev, territory=territory, cap=cap,
                    crop=crop, expiry=expiry, print_ok=print_ok, signed=True)
    rows = [
        record("Arch", "arch-31", 1, "world", 500, True, "2031-04-21T10:00+00:00"),
        record("Arch", "arch-31", 2, "world", 300, True, "2031-04-21T10:00+00:00"),
        record("Arch", "arch-31", 1, "world", 500, True, "2031-04-21T10:00+00:00"),
        record("Bridge", "bridge-08", 1, "EU", 0, False, None, False),
        record("Bridge", "bridge-08", 2, "EU", 0, True, None, False),
        record("Cove", None, 1, "world", 1000, True, None),
        record("Dusk", "dusk-22", 1, "world", 1000, True, "2031-04-21T08:00+02:00"),
    ]
    allowed, denied, unknown = [], [], []
    for photo, key in photos.items():
        bound = [r for r in rows if r["signed"] and r["key"] == key]
        selected = max(bound, key=lambda r: r["rev"]) if bound else None
        for medium in ("print", "web"):
            use = photo+":"+medium
            if selected is None:
                unknown.append(dict(use=use, missing="catalog_binding"))
                continue
            r = selected
            reason = None
            if r["expiry"] is not None and now >= instant(r["expiry"]):
                reason = "expired"
            elif not r["crop"]:
                reason = "crop_prohibited"
            elif medium == "print" and not r["print_ok"]:
                reason = "print_prohibited"
            elif medium == "web" and r["territory"] != "world":
                reason = "territory"
            elif medium == "print" and 400 > r["cap"]:
                reason = "print_cap"
            if reason:
                denied.append(dict(use=use, reason=reason))
            else:
                allowed.append(use)
    return dict(decision="HOLD" if unknown else ("REVISE" if denied else "READY"),
                allowed=sorted(allowed), denied=sorted(denied, key=lambda r: r["use"]),
                unknown=sorted(unknown, key=lambda r: r["use"]))


SOLVERS = dict(zip(TASKS, (solve_parcels, solve_repairkits, solve_meterbill,
                           solve_captions, solve_pantry, solve_permissions)))


def solve(task):
    """Return a newly computed reference object for a known task name."""
    if type(task) is not str or task not in SOLVERS:
        raise ValueError("unknown task")
    return SOLVERS[task]()
