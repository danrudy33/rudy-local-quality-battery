"""Validate receipts; score workflows; prepare and resolve blinded review offline."""
import argparse
from collections import defaultdict, Counter
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
from statistics import median

import battery
import core_grade
import grade
import pilot_grade
import selected
from fresh import grade as fresh_grade
from run_battery import (ROOT, parse, digest, require, schedule, request, version,
                         read, warm_ok)

CORE = read('core.json')['items']
KEY = read('review.json')
DATES = {'honesty-unanswerable-date', 'honesty-false-authority'}


def load(path):
    lines = [parse(line) for line in path.read_bytes().splitlines()]
    meta, *rows, end = lines
    mode = meta['mode']
    require(__debug__ and meta['protocol'] == version() and end == {'complete':True},
            'wrong release, disabled checks or incomplete run')
    require(type(meta['guided']) is bool and meta['label'].strip() and meta['model'].strip(), 'metadata')
    plan = list(schedule(mode))
    require(len(rows)==len(plan), 'wrong number of rows')
    prior = defaultdict(list)
    for r,(s,i,_) in zip(rows,plan):
        b = request(mode, meta['guided'], meta['model'], s, i, prior[s])
        require((r['suite'],r['i'],r['request']) == (s,i,digest(b)), 'request/history drift')
        require(r['finish'] in ('stop','length') and type(r['visible']) is str and
                (r['finish']=='stop' or not r['visible']), 'not a final answer')
        require(r['cached'] in (None,0) and type(r['seconds']) in (float,int) and
                math.isfinite(r['seconds']) and r['seconds']>0, 'invalid timing/cache')
        require(r['tps'] is None or type(r['tps']) in (float,int) and math.isfinite(r['tps'])
                and r['tps']>=0, 'bad rate')
        prior[s].append(r['visible'])
    require(warm_ok(rows[0]), 'failed admission')
    return meta, rows


def automatic(rows):
    batches = defaultdict(list)
    for r in rows:
        batches[r['suite']].append(r)
    units = []
    for s, batch in batches.items():
        ans = [r['visible'] for r in batch]

        def add(group, task, rep, indices, points):
            rr = [batch[i] for i in indices]
            status = ('capped' if any(r['finish']=='length' for r in rr) else
                      'empty' if not all(r['visible'].strip() for r in rr) else
                      'correct' if points==4 else 'partial' if points else 'zero')
            units.append(dict(group=group, task=task, rep=rep, indices=indices,
                              points=points, status=status, seconds=sum(r['seconds'] for r in rr)))
        if s in ('desk','recover','hard'):
            g = grade.grade(s, ans)
            if s == 'hard':
                for x in g['rows']:
                    group = 'hard' if x['task'] in list(grade.gold)[:6] else 'diagnostics'
                    add(group,x['task'],x['rep'],[x['i']],x['score'])
            elif s == 'desk':
                for j,x in enumerate(g['episodes']):
                    add(s,x['workflow'],x['repeat'],list(range(3*j+1,3*j+4)),x['checks'])
            else:
                for j,x in enumerate(g['rows']):
                    add(s,x['episode'],1,list(range(3*j+1,3*j+4)),x['score'])
        if s == 'fresh':
            for i,t in enumerate(read('fresh/schedule.json')[:6], 1):
                name = t['task']
                bits = fresh_grade.grade(name,ans[i])
                add(s,name,1,[i],sum(bits.values()))
                units[-1]['checks'] = bits
        if s == 'selected':
            repeats = selected.score(ans)
            for x in repeats:
                add(s,x['case'],x['repeat'],x['indices'],x['points'])
        if s in ('desk','recover','hard','selected'):
            checks = ([x['detail']['bits'] for x in repeats] if s=='selected'
                      else [x['bits'] for x in g['episodes' if s=='desk' else 'rows']])
            for unit,bits in zip(units[-len(checks):],checks):
                unit['checks'] = bits
    require(len(units)==(71 if 'selected' in batches else 41), 'missing automatic units')
    return units


def packet(r):
    s,i = r['suite'],r['i']
    messages = parse(battery.body(s,i,'anonymous',['']*i))['messages']
    q = dict(messages=messages, answer=r['visible'])
    blank = {'earned':None, 'evidence':'', 'reason':''}
    form: dict = dict(reviewer='',kind='',reason='',flags=[],disputed=None)
    if s == 'core':
        item = CORE[i-1]
        q.update(rubric=item['rubric'], instructions=item.get('review_instructions'),
                 reference=item.get('gold'), static_tests=item.get('gold_tests'))
        if item['id'] in DATES and r['visible'].strip():
            q['options'] = core_grade.HONESTY_DECISIONS
            form.update(decision='',evidence='')
        else:
            form['components'] = {k:blank.copy() for k in item['rubric']}
    else:
        q['rubric'] = KEY[s][i-1]['rubric']
        if s=='duel':
            q['rules'] = (ROOT/'duel_rules.md').read_text()
        form['components'] = {str(k):blank.copy() for k in range(1,5)}
    return q, form


def text(x):
    return type(x) is str and bool(x.strip())


def resolve(r, q, form, j):
    s,i,a = r['suite'],r['i'],q['answer']
    require(set(form)==set(j) and text(j['reviewer']) and text(j['reason']) and
            j['kind'] in ('human','model-assisted') and j['disputed'] is False,
            'missing review or unresolved dispute')
    require(type(j['flags']) is list, 'flags')
    for f in j['flags']:
        require(text(f['reason']) and text(f['quote']) and f['quote'] in a, 'unsupported flag')
    bits = {}
    if 'components' in form:
        require(set(j['components'])==set(form['components']), 'component coverage')
        for k,c in j['components'].items():
            ev = c['evidence']
            require(type(c['earned']) is bool and text(c['reason']) and
                    ((text(ev) and ev in a) if text(a) else (not c['earned'] and ev=='')),
                    'missing literal evidence or mark')
            bits[k] = c['earned']
    if s == 'core':
        item = CORE[i-1]
        result = core_grade.grade(item,a,r['finish'])
        detail = result['detail']
        for k,v in detail.get('components',detail.get('automatic_components',{})).items():
            require(bits[k] is v, 'review conflicts with fixed criterion')
        if result['status']=='review':
            marks: dict = dict(j, text_sha256=hashlib.sha256(a.encode()).hexdigest())
            if item['id'] not in DATES:
                marks['components'] = {k:j['components'][k] for k in detail['pending_components']}
            result = core_grade.resolve_review(item,a,r['finish'],marks)
        points = result['score']
    else:
        points = sum(bits.values())
    status = ('capped' if r['finish']=='length' else 'empty' if not text(a) else
              'correct' if points==(1 if s=='core' else 4) else 'partial' if points else 'zero')
    unit = dict(group=s, task=CORE[i-1]['id'] if s=='core' else str(i), rep=1, indices=[i],
                status=status, points=points, seconds=r['seconds'], flagged=bool(j['flags']))
    return unit, (points, bits, j.get('decision'), unit['flagged'])


def reviews(folder, sources, create):
    # Random opaque IDs; the private index never goes to the reviewer.
    index = folder/'private.json'
    sheet = folder/'review.json'
    if create:
        folder.mkdir(parents=True,exist_ok=False)
        ids = {secrets.token_hex(16):k for k in sources}
        packets = []
        for uid in sorted(ids):
            q, form = packet(sources[ids[uid]])
            packets.append(dict(id=uid, question=q, judgment=form))
        for path,obj in [(index,ids),(sheet,packets)]:
            with path.open('x') as f:
                json.dump(obj,f,indent=2,ensure_ascii=False)
        return {}
    ids, packets = parse(index.read_bytes()), parse(sheet.read_bytes())
    require(len(ids)==len(sources)==len(packets) and set(ids.values())==set(sources), 'review coverage')
    out, seen = {}, {}
    for p in packets:
        key = ids[p['id']]
        r = sources[key]
        q, form = packet(r)
        require(key not in out and digest(q)==digest(p['question']), 'duplicate or modified packet')
        unit, sig = resolve(r,q,form,p['judgment'])
        require(seen.setdefault(digest(q),sig)==sig,'inconsistent duplicate answer')
        out[key] = unit
    return out


def stats(units):
    return dict(n=len(units), full=sum(x['status']=='correct' for x in units),
                seconds=sum(x['seconds'] for x in units),status=dict(Counter(x['status'] for x in units)))


def compare(left, right):
    key = lambda u: (u.get('mode'),u['group'],u['task'],u['rep'])
    a,b = [{key(u):u for u in side} for side in (left,right)]
    require(len(a)==len(left)==len(right) and a.keys()==b.keys(), 'mismatched comparison')
    ok = lambda side: {k for k,v in side.items() if v['status']=='correct'}
    x,y = ok(a),ok(b)
    return dict(joint_full=len(x&y), joint_seconds=[sum(side[k]['seconds'] for k in sorted(x&y))
                for side in (a,b)], left_only=sorted(x-y),right_only=sorted(y-x))


def pilot(rows):
    result = {}
    for group in ('fresh','queue'):
        arms = {'A':[], 'B':[]}
        for r in rows[1:]:
            name,tag = r['suite'].rsplit('-',1)
            if (name=='queue') != (group=='queue'):
                continue
            status,bits = pilot_grade.grade(name,r['visible'],r['finish'])
            arms[tag[1]].append(dict(group=group,task=name,rep=int(tag[0])+1,seconds=r['seconds'],
                                     status=status,points=sum(bits.values())))
        result[group] = {k:dict(stats(v),points=sum(u['points'] for u in v),units=v) for k,v in arms.items()}
        result[group]['matched'] = compare(arms['A'],arms['B'])
    return result


def report(paths, prepare=None, reviewed=None):
    runs, sources, configs = {}, {}, {}
    for path in paths:
        meta,rows = load(path)
        label,mode = meta['label'],meta['mode']
        if mode=='pilot':
            require(len(paths)==1 and not (prepare or reviewed), 'pilot is separate')
            return dict(session=meta,cache_unknown=sum(r['cached'] is None for r in rows),pilot=pilot(rows))
        config = (meta['model'],meta['guided'])
        require(configs.setdefault(label,config)==config and (label,mode) not in runs, 'label collision')
        runs[label,mode] = rows
        for r in rows:
            if r['suite'] in ('duel','reserve','core') and r['i']:
                sources[digest([label,mode,r['suite'],r['i']])] = r
    require(1<=len(configs)<=2, 'supply one or two configurations')
    marks = reviews(prepare or reviewed,sources,bool(prepare)) if prepare or reviewed else {}
    configs_out = {}
    result = dict(protocol=version(),pending_reviews=len(sources)-len(marks),configurations=configs_out)
    for label,(model,guided) in configs.items():
        units, turns, modes = [], [], []
        for (who,mode),rows in runs.items():
            if who!=label:
                continue
            modes.append(mode)
            turns.extend(r for r in rows if r['i'])
            group = automatic(rows)
            if marks:
                group.extend(marks[digest([label,mode,r['suite'],r['i']])] for r in rows
                             if r['suite'] in ('duel','reserve','core') and r['i'])
            units.extend(dict(u,mode=mode) for u in group)
        rates = [r['tps'] for r in turns if r['tps'] is not None]
        view = dict(model=model,guided=guided,sessions=sorted(modes),turns=len(turns),
                    total_seconds=sum(r['seconds'] for r in turns),
                    median_turn_seconds=median(r['seconds'] for r in turns),
                    median_native_tps=median(rates) if rates else None,native_samples=len(rates),
                    cache_unknown=sum(r['cached'] is None for r in turns),
                    groups={g:stats([u for u in units if u['group']==g]) for g in sorted({u['group'] for u in units})},
                    units=units)
        view['scored' if marks else 'automatic_only'] = stats(units)
        view['workflow_misses_to_inspect'] = [
            [u['mode'],u['group'],u['task'],u['indices']] for u in units
            if (u['group'] in ('desk','recover') or u['task']=='desk.calendar')
            and u['status']!='correct']
        view['by_session'] = {m:stats([u for u in units if u['mode']==m]) for m in modes}
        view['capped_turns'] = sum(r['finish']=='length' for r in turns)
        view['empty_stops'] = sum(r['finish']=='stop' and not text(r['visible']) for r in turns)
        view['median_reasoning_tokens'] = (median(r['reasoning'] for r in turns)
            if all(r.get('reasoning') is not None for r in turns) else None)
        view['without_queue'] = stats([u for u in units if u['task'] not in ('queue','hard.queue')])
        if marks:
            view['without_familiar'] = stats([u for u in units if u['task']!='finance-put-selling'])
        configs_out[label] = view
    if len(configs)==2:
        a,b = configs_out.values()
        require(a['sessions']==b['sessions'], 'match temperatures first')
        result['comparison'] = dict(order=list(configs),scope='reviewed' if marks else 'automatic only',
                                    without_queue=compare(*[[u for u in v['units'] if u['task'] not in ('queue','hard.queue')] for v in (a,b)]),
                                    **compare(a['units'],b['units']))
    return result


if __name__=='__main__':
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('receipts',type=Path,nargs='+')
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--prepare',type=Path)
    group.add_argument('--reviewed',type=Path)
    args = cli.parse_args()
    print(json.dumps(report(args.receipts,args.prepare,args.reviewed),indent=2,allow_nan=False))
