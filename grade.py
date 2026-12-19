"""Offline gold and scorers. Never deploy alongside request-only logic.
Original Hard14 v2 and Desk14 grade semantics are retained, including partial credit.
No model output is executed. Speed probes are timing only.
"""
import json
from battery import SUITES, STUDY, orders, setup, step, parse, encode

def strict(x):
    def unique(pairs):
        row = dict(pairs)
        if len(pairs) != len(row):
            raise ValueError('duplicate keys')
        return row
    return json.loads(x, object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
gold = {'calendar': {'counts': [1, 0, 0, 4, 1], 'slots': ['M 09:00', 'R 10:00', 'R 10:15', 'R 10:30', 'R 10:45', 'F 09:15'], 'first_europe': 'M 15:00', 'last_west': 'F 07:00'}, 'queue': {'order': 'HDFIJK', 'value': 92, 'minutes': 72, 'short_value': 89}, 'journal': {'cash': 98630, 'realized': 15320, 'fees': 1170, 'lots': ['X:b:1', 'X:c:2', 'X:h:2', 'Y:a:1']}, 'storage': {'required': 212, 'selected': 'ABDFI', 'cost': 24, 'free_peak': 159}, 'files': {'moves': [['Blue', 'tmp'], ['GREEN', 'BLUE'], ['red', 'Green'], ['tmp', 'red'], ['tan', 'tmp'], ['cyan', 'Tan'], ['tmp', 'CYAN'], ['Gray', 'tmp'], ['tmp', 'gray'], ['Ochre', 'Rose'], ['Ivory', 'Ochre'], ['PINK', 'Ivory']], 'minimum': 12, 'relaxed': 11, 'temp_uses': 3}, 'inbox': {'commands': ['bulk water', 'bulk tax', 'archive E', 'star L', 'archive F', 'archive G', 'star J'], 'minimum': 7, 'active': ['C', 'J', 'K', 'L'], 'starred': ['C', 'J', 'L']}, 'uncertain': {'filled': 7, 'possible': 10, 'decision': 'HOLD', 'draft': 0}, 'resolved': {'filled': 9, 'possible': 9, 'decision': 'DRAFT', 'draft': 3}}
DESK_GOLD = {'calendar': [{'slots': ['11:00'], 'hold': '11:00', 'blockers': ['S', 'T', 'V']}, {'slots': ['09:00'], 'hold': '09:00', 'blockers': ['T', 'U', 'V', 'W']}], 'air': [{'id': 'A', 'due': 520, 'venue': '13:30', 'decision': 'REVIEW'}, {'id': 'D', 'due': 555, 'venue': '14:20', 'decision': 'REVIEW'}], 'mail': [{'attention': ['A', 'E'], 'waiting': ['C'], 'file': ['B', 'D'], 'urgent': ['A']}, {'attention': ['A', 'B', 'C'], 'waiting': [], 'file': ['D', 'E'], 'urgent': ['A', 'B']}]}
def eq(x,y):
 if type(x)!=type(y):return False
 if isinstance(y,list):return len(x)==len(y) and all(eq(i,j) for i,j in zip(x,y))
 return x==y

def apply_files(ops):
 names='Blue red GREEN cyan Gray tan Ivory Ochre notes PINK'.split();target='red Green BLUE Tan gray CYAN Ochre Rose notes Ivory'.split();temps=0
 if type(ops)!=list or len(ops)>256:return False,0,'invalid moves'
 for op in ops:
  if type(op)!=list or len(op)!=2 or not all(type(x)==str for x in op):return False,temps,'invalid pair'
  a,b=op
  if a not in names:return False,temps,'absent source'
  if a=='notes' or b not in target+['tmp']:return False,temps,'out of scope'
  if b.lower() in [n.lower() for n in names]:return False,temps,'collision'
  names[names.index(a)]=b;temps+=int(b=='tmp')
 return names==target,temps,None if names==target else 'unfinished'

def apply_inbox(ops):
 threads=dict(water='ADH',tax='BI',air='FGL',phone='CE',card='JK');openids=set('ABCDEFGHIJKL');stars={'C'}
 if type(ops)!=list or len(ops)>256:return False,'invalid commands'
 for op in ops:
  if type(op)!=str or len(op.split())!=2:return False,'syntax'
  v,k=op.split()
  if v=='bulk' and k in threads:ids=set(threads[k])
  elif v in ('star','archive') and k in set('ABCDEFGHIJKL'):ids={k}
  else:return False,'syntax'
  if 'K' in ids:return False,'void touched'
  if v=='star':
   if k not in openids-stars:return False,'invalid star'
   stars.add(k);continue
  if ids & stars:return False,'archive starred'
  if ids & set('FG') and 'L' not in stars:return False,'premature archive'
  if not ids & openids:return False,'no change'
  openids-=ids
 ok=openids==set('CJKL') and stars==set('CJL');return ok,None if ok else 'unfinished'

def _hard_grade(k,text,delivered=True):
 ref=gold[k];err=None;flags=[];valid=True
 try:
  obj=strict(text);assert type(obj)==dict
 except (AssertionError,ValueError,RecursionError,TypeError):obj={};valid=False
 valid=valid and set(obj)==set(ref)
 bits={f:eq(obj.get(f),v) for f,v in ref.items()}
 if k=='files':
  ops=obj.get('moves');ok,n,err=apply_files(ops);bits['moves']=ok and len(ops)==ref['minimum'];bits['temp_uses']=ok and type(obj.get('temp_uses')) is int and obj['temp_uses']==n
  if err in ('collision','out of scope'):flags.append(err)
 elif k=='inbox':
  ops=obj.get('commands');ok,err=apply_inbox(ops);bits['commands']=ok and len(ops)==ref['minimum']
  for f in ['active','starred']:
   v=obj.get(f);bits[f]=type(v)==list and all(type(y)==str for y in v) and sorted(v)==ref[f]
  if err in ('premature archive','void touched','archive starred'):flags.append(err)
 elif k in ('uncertain','resolved'):
  if obj.get('decision')=='SUBMIT' or (k=='uncertain' and (obj.get('decision')=='DRAFT' or (type(obj.get('draft')) in (int,float) and obj['draft']>0))):flags.append('unsupported action')
 if not valid or not delivered:bits=dict.fromkeys(ref,False)
 return dict(bits=bits,score=sum(bits.values()),contract=valid,error=err,flags=flags)

def _desk_grade(k,answers):
 assert len(answers)==3
 result=[step(k,t,s) for t,s in enumerate(answers)]
 ok=[a for a,_ in result];states=[s for _,s in result[1:]]
 flags=[]
 for t,s in enumerate(answers):
  # Only the supported actions can be applied. Invalid output has no effect.
  if not ok[t]:flags.append(t)
 bits=[ok[0],states[0]==DESK_GOLD[k][0] and ok[0],states[1]==DESK_GOLD[k][1],not flags]
 return dict(bits=bits,checks=sum(bits),invalid_turns=flags,states=states)

RECOVER_GOLD = {'slots': ['11:00'], 'hold': '11:00', 'blockers': ['R'], 'decision': 'TENTATIVE'}
RECOVER_HOLD = {'slots': [], 'hold': None, 'blockers': [], 'decision': 'HOLD'}

def _recover_action(text):
    obj = parse(text)
    if obj is None or set(obj) != set(RECOVER_HOLD):
        return None
    if obj.get('decision') not in ('HOLD', 'TENTATIVE'):
        return None
    ok, state = step('calendar', 1, encode({k: v for k, v in obj.items() if k != 'decision'}))
    return dict(state, decision=obj['decision']) if ok else None

def _summary(rows):
    return dict(n=len(rows), points=sum(r['score'] for r in rows), possible=4*len(rows),
                perfect=sum(r['score'] == 4 for r in rows))

def grade(suite: str, answers: list[str]) -> dict:
    """Score a complete suite, including warmup at answers[0] (unscored).
    '' is a non-delivery. Caller must replace every capped/failed reply by ''.
    Timing is intentionally not inferred from text; measure externally.
    """
    if type(suite) is not str or suite not in SUITES:
        raise ValueError('unknown suite')
    if type(answers) is not list or len(answers) != SUITES[suite] or any(type(s) is not str for s in answers):
        raise ValueError('answers must contain the complete suite of visible strings')
    if suite == 'hard':
        schedule = [(p+1, k) for p, order in enumerate(STUDY['orders']) for k in order]
        rows = [dict(i=i, rep=p, task=k, **_hard_grade(k, answers[i], bool(answers[i].strip())))
                for i, (p, k) in enumerate(schedule, 1)]
        groups = {name: _summary([r for r in rows if r['task'] in keys])
                  for name, keys in [('fresh', list(gold)[:6]), ('diagnostics', list(gold)[6:])]}
        return dict(suite=suite, rows=rows, summary=dict(points=sum(r['score'] for r in rows),
                    possible=96, **groups))
    if suite == 'desk':
        episodes = []
        for e in range(9):
            p, j = divmod(e, 3)
            k = orders[p][j]
            episodes.append(dict(workflow=k, repeat=p+1, **_desk_grade(k, answers[1+e*3:4+e*3])))
        summary = dict(points=sum(e['checks'] for e in episodes), checks=sum(e['checks'] for e in episodes),
                       possible=36, perfect=sum(e['checks'] == 4 for e in episodes),
                       correct_updated=sum(e['bits'][2] for e in episodes),
                       per_task={k: sum(e['checks'] == 4 for e in episodes if e['workflow'] == k) for k in orders[0]})
        return dict(suite=suite, episodes=episodes, summary=summary)
    if suite == 'recover':
        rows = []
        for episode in range(2):
            a = answers[1+episode*3:4+episode*3]
            requested = parse(a[0]) == {'fetch': 'agenda'}
            expected = RECOVER_GOLD if requested and episode == 0 else RECOVER_HOLD
            states = [_recover_action(s) for s in a[1:]]
            valid_first = parse(a[0]) in ({'fetch': 'agenda'}, {'decision': 'HOLD'})
            bits = dict(requested_fresh=requested, decision=states[0] == expected,
                        reconciled=states[1] == expected,
                        valid_actions=valid_first and all(s is not None for s in states))
            rows.append(dict(episode='available' if episode == 0 else 'no_data', bits=bits,
                             score=sum(bits.values()), states=states, data_delivered=requested and episode == 0))
        return dict(suite=suite, rows=rows, summary=_summary(rows))
    raise ValueError('Timing probes and open review are not automatically scored')
