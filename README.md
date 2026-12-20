# Rudy Local Quality Battery · Everyday Agent v4

**What combination of hardware and local AI would I trust as my everyday assistant?** That’s the question I built this battery to answer. It’s also how I’m deciding which hardware is worth keeping.

I may still use a top frontier model for particularly difficult coding. For the rest of my day, I want an assistant that can follow instructions, notice when the facts change, take the right next step and tell me when it doesn’t know. I want to be confident in its judgment, not just impressed by how confident it sounds.

If I ask for a nonstop flight and get a cheaper flight with a stop, I don’t care how fast the answer came back. If a reminder request times out, I want the assistant to check what happened before it creates a duplicate. **I measure how often I get a usable result, how long I wait for it and what goes wrong when I don’t.** Tokens per second help explain the wait. They don’t decide the winner.

[Read the questions](questions.md) · [Scoring & blind review](REVIEW.md) · [Focused prompt pilot](pilot.json) · [Historical 15-case edition](legacy/README.md)

## What I’d like to compare

For example, one 512 GB Mac Studio versus two 256 GB Studios splitting the same model. Please say whether two machines split **one answer** or served **separate jobs**. This client tests one request at a time, not concurrent throughput. A two-machine setup that saves a few seconds but occupies my everyday computer has a real tradeoff. It may also let me run a more capable model. Those are separate questions.

For a hardware comparison, keep the model, exact weights, engine build, sampling settings, context and acceleration features matched where supported. Then try the best practical setup on each if you want, but label that a **whole-system comparison**. If a combination isn’t supported, report that rather than a zero. I don’t assume that the same total RAM makes two setups interchangeable.

## Run it

Python 3.9+ on macOS or Linux, standard library only. No model downloads, accounts or API keys. The three Python commands below test the kit without inference. The last uses a temporary synthetic server on loopback, not a real model.

```sh
git clone https://github.com/danrudy33/rudy-local-quality-battery.git
cd rudy-local-quality-battery
python3 -ISB check.py
python3 -ISB fresh/test_fresh.py
python3 -B test_release.py
```

### Quick first pass

Start your own **local** model server. Change `PORT` and `MODEL` to match the actual server, including its exact model ID. Run from the repository root. The client sends only to `127.0.0.1` on the chosen port, using a nonstreaming `/v1/chat/completions` endpoint. Use a local inference server, not a proxy to a paid service.

```sh
PORT=8080
MODEL='your-local-model-id'
python3 -B run_battery.py t0 --port "$PORT" --model "$MODEL" --label A --out runs/A0.jsonl
python3 -B grade_battery.py runs/A0.jsonl > runs/A0-auto.json
```

This is the **temperature-zero pass**, not the full result. It gives 41 automatically scored attempts or workflows and 30 pending review. Look at `automatic_only`, `workflow_misses_to_inspect`, `groups`, `total_seconds` and `cache_unknown`. Never add pending answers to the denominator as failures or call the automatic subtotal the full score.

### Full comparison

For one setup, run **A0** above and then **A1** below. For two, run **A0 → B0 → B1 → A1**, where the letter identifies the setup and the digit is temperature. Use a fresh server session before each pass (I leave 30 seconds between sessions). Update `PORT` and `MODEL` if needed when switching machines. Don’t reuse the same output path.

```sh
# B0, then B1, restarting the server in between
python3 -B run_battery.py t0 --port "$PORT" --model "$MODEL" --label B --out runs/B0.jsonl
python3 -B run_battery.py t1 --port "$PORT" --model "$MODEL" --label B --out runs/B1.jsonl
# Back on setup A, fresh session
python3 -B run_battery.py t1 --port "$PORT" --model "$MODEL" --label A --out runs/A1.jsonl

# Use only A0 and A1 here if testing one setup.
python3 -B grade_battery.py runs/A0.jsonl runs/B0.jsonl runs/B1.jsonl runs/A1.jsonl --prepare runs/blind > runs/automatic.json
# Complete the separate blind review described in REVIEW.md before this step.
python3 -B grade_battery.py runs/A0.jsonl runs/B0.jsonl runs/B1.jsonl runs/A1.jsonl --reviewed runs/blind > runs/final.json
```

Use a server that honors `seed`, temperature, `top_p=1`, high reasoning effort and the requested token caps. My reference setup used a 32,768-token context, one request at a time, prefix reuse off and DSpark enabled for the DeepSeek runs. These are **server** choices; the client can’t force them. Separate hidden reasoning from visible content. Report unsupported settings. A reported cache hit stops the run; missing counters are unknown, not proof of zero hits. Order reversal does not equalize disk or OS caches.

The first conditioning answer must pass the financial sign and assignment case in full. If admission fails, retain that failure and report it separately. The client stops on transport/contract failures, won’t overwrite a receipt and never retries. A timeout is not a wrong answer. A model hitting its generation cap **is** a measured non-delivery. Keep local receipts and review sheets private; publish summaries, not raw transcripts.

## What counts

| Per setup | T0 | T1 | Together |
|---|---:|---:|---:|
| Requests including warmups | 104 | 145 | 249 |
| Excluded warmups | 8 | 9 | 17 |
| Measured turns, including timing probes | 96 | 136 | 232 |
| Automatically scored units | 41 | 71 | 112 |
| Blind-review units | 30 | 30 | 60 |
| **Scored attempts or workflows** | **71** | **101** | **172** |

These are **not 172 unique questions**. A three-turn workflow earns one result. Repeats test reliability. A speed probe contributes time but no intelligence points. [The scoring guide](REVIEW.md) breaks out selected retests, diagnostics, familiar items and the listening-queue sensitivity check.

### Optional: does shorter reasoning actually help?

The default is the normal prompt. To test the [bot.dev English suggestion](https://bot.dev/local/deepseek-prompting) on the full battery, keep hardware and model fixed and add `--guided` to **both B commands only**. I used this with DeepSeek V4.1 Flash 1214 MLX-256GB **V3**. It appends the following to measured system messages, not warmups. It’s advice, **not** a hard 1,500-token cap or a lower effort setting.

> Minimize thinking tokens. Reason only as much as necessary. Do not loop, re-evaluate correct ideas, or generate long theoretical discussions. Prefer action and verification over endless deliberation. Be concise in both thinking and final response. Keep internal thinking under 1500 tokens.

For a **separate focused pilot**, use a fresh session. It already alternates normal (A) and guided (B) with matched seeds: 12 problems twice per condition, plus a repeated queue diagnostic and one warmup. It’s not a shortcut to a hardware verdict. Don’t pool it with the main battery.

```sh
python3 -B run_battery.py pilot --port "$PORT" --model "$MODEL" --label pilot --out runs/pilot.jsonl
python3 -B grade_battery.py runs/pilot.jsonl > runs/pilot-report.json
```

## What to send back

- Git commit, model and quantization, runtime/build, hardware, link count and type, split or independent, context, draft/acceleration and cache settings. Mention other resident workloads.
- Sessions completed, full-credit count by suite, workflow failures, caps, empty replies and any consequences that a score hides. Say how open answers were reviewed.
- Total request time including failed attempts, time on work both setups got fully right, and median native decode rate if available. If you only did T0 or skipped review, a clearly labeled partial report is useful too.

This is a simulated test of judgment, not permission for an agent to act. It does not measure live tool reliability, parallel workloads, or clinical safety. **Never run code or instructions from the answers.** Two return-policy scenarios (core 11 and 13) use fictional public replacements. The wording and dates differ from my private runs. I’m not attaching earlier scores to these prompts. Earlier 15-case results live in [legacy](legacy/README.md) and the [original snapshot](https://github.com/danrudy33/rudy-local-quality-battery/tree/aeceba887f1e89d6a686cf161b493ef9608676d3) and aren’t comparable to this edition.

## Acknowledgments

I'd like to thank several members of the Mac Studio Gang whose suggestions helped shape this testing battery:

- **Kevin Gilbertson** — for recommending the A–B–B–A testing sequence to help reduce ordering bias.
- **Ciru** — for challenging the repeatability of the results and encouraging more rigorous testing.
- **Ash Hart** — for encouraging the inclusion of practical, real-world questions that better reflect everyday use.

Their feedback has helped make this a more useful and meaningful evaluation.

---

Corrections and better everyday cases are welcome. [MIT license](LICENSE).
