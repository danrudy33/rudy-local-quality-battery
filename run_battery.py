"""Everyday Agent: local, sequential, non-streaming client. No tools or retries."""
import argparse
import copy
import hashlib
import http.client
import json
import math
import os
import time
from pathlib import Path

import battery
import t1_inputs
from check import fresh_body, read

ROOT = Path(__file__).resolve().parent
PILOT = read('pilot.json')
GUIDE = PILOT['steer']
FILES = ('battery.py t1_inputs.py check.py run_battery.py grade_battery.py grade.py '
         'core.json core_grade.py review.json duel_rules.md selected.py protocol.json '
         'schedule.json fresh/prompts.json fresh/schedule.json fresh/solution.py '
         'fresh/grade.py pilot.json pilot_grade.py pilot_keys.py').split()


def digest(obj):
    data = json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(',', ':')).encode()
    return hashlib.sha256(data).hexdigest()


def version():
    return digest({k: hashlib.sha256((ROOT/k).read_bytes()).hexdigest() for k in FILES})


def require(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), 'duplicate JSON field')
    return dict(pairs)


def parse(data):
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda s: require(False, 'invalid number'))


def schedule(mode):
    if mode == 'pilot':
        yield 'warm', 0, 600
        names = list(PILOT['fresh']) + ['queue']
        orders = ([0,4,8,1,5,9,2,6,10,3,7,11,12], [10,3,7,11,12,8,1,5,9,2,6,0,4])
        for rep, order in enumerate(orders):
            for n in order:
                for arm in ('AB' if (n+rep)%2 == 0 else 'BA'):
                    yield names[n]+'-'+str(rep)+arm, 1, 1500
        return
    require(mode in ('t0', 't1'), 'bad session')
    sizes = dict(battery.SUITES, fresh=7)
    if mode == 't1':
        sizes['selected'] = t1_inputs.COUNT
    for s, size in sizes.items():
        for i in range(size):
            timeout = 600 if s in ('desk','recover','speed') else 1500
            yield s, i, t1_inputs.timeout(s, i) if s == 'selected' else timeout


def request(mode, guided, model, s, i, prior):
    b: dict
    temp = int(mode == 't1')
    if mode == 'pilot':
        require(not guided, 'pilot already includes both arms')
        b = dict(copy.deepcopy(PILOT['diagnostic' if i else 'warm']), model=model)
        if i:
            name, tag = s.rsplit('-', 1)
            n = (list(PILOT['fresh'])+['queue']).index(name)
            b['seed'] = 18120000 + n + 100*int(tag[0])
            if name != 'queue':
                b['messages'] = [dict(role='system', content=PILOT['system']),
                                 dict(role='user', content=PILOT['fresh'][name])]
            guided = tag[1] == 'B'
    elif s == 'fresh':
        b = (fresh_body(temp*6+i-1, model) if i else
             dict(parse(battery.body('hard', 0, model, [])), temperature=temp, seed=15160900+temp))
    elif temp and s not in ('hard','desk'):
        b = parse(t1_inputs.sample(s, i, model, prior))
    else:
        b = dict(parse(battery.body(s, i, model, prior)), temperature=temp)
    if guided and i:
        m = b['messages'][0]
        require(m['role']=='system' and GUIDE not in m['content'], 'system drift')
        m['content'] += '\n\n' + GUIDE
    return b


def call(port, timeout, b):
    body = json.dumps(b, ensure_ascii=False, separators=(',', ':')).encode()
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        start = time.monotonic()
        conn.request('POST', '/v1/chat/completions', body, {'Content-Type':'application/json'})
        resp = conn.getresponse()
        require(resp.status == 200, 'HTTP status '+str(resp.status))
        raw = resp.read(16777217)
        seconds = time.monotonic() - start
        require(seconds <= timeout and len(raw) <= 16777216, 'response limit exceeded')
    finally:
        conn.close()
    obj = parse(raw)
    require(len(obj['choices']) == 1 and not obj.get('error'), 'invalid completion')
    if 'model' in obj:
        require(obj['model'] == b['model'], 'server returned different model ID')
    c = obj['choices'][0]
    msg, finish = c['message'], c['finish_reason']
    require(finish in ('stop','length') and msg.get('role') == 'assistant' and
            not msg.get('tool_calls') and not msg.get('function_call'), 'unexpected finish or action')
    text = '' if finish == 'length' else msg['content']
    require(isinstance(text, str) and '<think>' not in text and '</think>' not in text,
            'server must separate reasoning from visible answers')
    usage, timing = obj.get('usage') or {}, obj.get('timings') or {}
    cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens')
    native = timing.get('cached_n')
    require(cached in (0,None) and native in (0,None), 'cache hit; stop and investigate')
    tps = timing.get('predicted_per_second')
    require(tps is None or type(tps) in (int,float) and math.isfinite(tps) and tps>=0, 'bad timing')
    counts = dict(prompt=usage.get('prompt_tokens'), completion=usage.get('completion_tokens'),
                  reasoning=(usage.get('completion_tokens_details') or {}).get('reasoning_tokens'))
    require(all(v is None or type(v) is int and v>=0 for v in counts.values()), 'invalid usage')
    return dict(visible=text, finish=finish, seconds=seconds, tps=tps,
                cached=cached if cached is not None else native, **counts)


def warm_ok(row):
    # Local admission check only. Neither the key nor grading data enter a request.
    from core_grade import grade
    return grade(read('core.json')['items'][1], row['visible'], row['finish'])['score'] == 1


def collect(mode, guided, model, label, port, out):
    require(__debug__ and model.strip() and label.strip() and 0 < port < 65536, 'invalid options')
    require(not (guided and mode=='pilot'), 'pilot includes guidance comparison')
    meta = dict(protocol=version(), mode=mode, guided=guided, model=model, label=label)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x', encoding='utf8') as f:
        def save(x):
            print(json.dumps(x, ensure_ascii=False, allow_nan=False), file=f, flush=True)
        save(meta)
        history = {}
        for j,(s,i,timeout) in enumerate(schedule(mode)):
            prior = history.setdefault(s, [])
            b = request(mode, guided, model, s, i, prior)
            print(j+1, s, i, flush=True)
            row = dict(suite=s, i=i, request=digest(b), **call(port, timeout, b))
            save(row)
            if j == 0:
                require(warm_ok(row), 'first warmup failed; retain as failed admission')
            prior.append(row['visible'])
        save({'complete': True})


if __name__ == '__main__':
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('session', choices=['t0','t1','pilot'])
    cli.add_argument('--guided', action='store_true')
    cli.add_argument('--model', required=True)
    cli.add_argument('--label', required=True, help='same configuration name for t0 and t1')
    cli.add_argument('--port', required=True, type=int)
    cli.add_argument('--out', required=True, type=Path)
    a = cli.parse_args()
    collect(a.session, a.guided, a.model, a.label, a.port, a.out)
