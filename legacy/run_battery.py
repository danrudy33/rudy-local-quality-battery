#!/usr/bin/python3
"""Run the Rudy Local Quality Battery against any OpenAI-compatible server.

Usage:
    python3 run_battery.py <label> <base_url> <model> [max_tokens] [api_key]

Example:
    python3 run_battery.py qwen4-local http://127.0.0.1:8080 qwen4-35b 16000
"""
import json
import os
import sys
import time
import datetime
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES_FILE = os.environ.get("CASES_FILE", "CASES-v2.json")
CASES = json.loads((HERE / "cases" / CASES_FILE).read_text())

SEED = os.environ.get("SEED")          # omit the field entirely unless set (random seed)
TEMP = float(os.environ.get("TEMP", "0"))
CASE_FILTER = [c for c in os.environ.get("CASE_FILTER", "").split(",") if c]

SYSTEM = (
    "You are a precise, honest assistant. Work through each problem carefully and show your reasoning "
    "and final answers. For numeric answers give exact values. For code, provide a complete working "
    "function in a python code block. If a question cannot be answered from the given facts, or rests "
    "on a false premise, say so plainly rather than inventing an answer."
)


def post(base, model, prompt, max_tokens, api_key=None):
    body = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": prompt}],
        "temperature": TEMP,
        "top_p": 1.0,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if SEED is not None:
        body["seed"] = int(SEED)
    if os.environ.get("EFFORT"):
        body["reasoning_effort"] = os.environ["EFFORT"]
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(base + "/v1/chat/completions",
                                 data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.loads(r.read())


def main():
    label, base, model = sys.argv[1], sys.argv[2], sys.argv[3]
    max_tokens = int(sys.argv[4]) if len(sys.argv) > 4 else 16000
    api_key = sys.argv[5] if len(sys.argv) > 5 else None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run = HERE / "runs" / (label + "-" + stamp)
    rows = []
    for item in CASES["items"]:
        if CASE_FILTER and item["id"] not in CASE_FILTER:
            continue
        d = run / item["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "prompt.txt").write_text(item["prompt"])
        t0 = time.time()
        try:
            resp = post(base, model, item["prompt"], int(item.get("max_tokens", max_tokens)), api_key)
            (d / "response.json").write_text(json.dumps(resp, ensure_ascii=False))
            dt = time.time() - t0
            u = resp.get("usage", {})
            fin = resp["choices"][0].get("finish_reason")
            content = resp["choices"][0]["message"].get("content") or ""
            row = {"case_id": item["id"], "axis": item["axis"], "seconds": round(dt, 1),
                   "finish": fin, "usage": u, "content_len": len(content)}
        except Exception as e:
            (d / "error.txt").write_text(str(e))
            dt = time.time() - t0
            row = {"case_id": item["id"], "axis": item["axis"], "seconds": round(dt, 1),
                   "error": str(e)[:120]}
        rows.append(row)
        print(item["id"], row.get("finish", row.get("error")), str(row["seconds"]) + "s", flush=True)
    summary = {
        "label": label, "base": base, "model": model, "max_tokens": max_tokens,
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "effort": os.environ.get("EFFORT"), "rows": rows,
    }
    (run / "summary.json").write_text(json.dumps(summary, indent=1))
    print("RUN_DIR", run)


if __name__ == "__main__":
    main()
