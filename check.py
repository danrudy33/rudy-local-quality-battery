"""Offline only. No network, inference, or execution of candidate responses."""
import sys,json,hashlib,importlib.util
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D));import battery
read=lambda f:json.loads((D/f).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
def fresh_body(index,model):
    if type(index)!=int or not 0<=index<12 or type(model)!=str or not model.strip():raise ValueError('input')
    p=read('fresh/prompts.json');r=read('fresh/schedule.json')[index];task=r.pop('task')
    return dict(r,model=model,messages=[dict(role='system',content=p['system']),dict(role='user',content=p['items'][task])])
def test():
    assert __debug__
    import t1_inputs
    for i in range(12): fresh_body(i,'example')
    t1_inputs.sample('selected',0,'example',[])
    assert not {'grade','core_grade','selected','solution','fresh.grade','fresh.solution'}.intersection(sys.modules)
    assert not any(Path(m.__file__).resolve().name in {'grade.py','core_grade.py','selected.py','solution.py'}
                   for m in tuple(sys.modules.values()) if getattr(m,'__file__',None))
    import grade,core_grade
    schedule=read('schedule.json');core=read('core.json');keys=read('review.json')
    assert sha((D/'battery.py').read_bytes())==schedule['sha256']
    assert list(battery.SUITES)==['desk','recover','speed','hard','duel','core','reserve']
    n=0
    for s,size in battery.SUITES.items():
        prior=[];assert len(schedule['suites'][s])==size
        for i,meta in enumerate(schedule['suites'][s]):
            r=json.loads(battery.body(s,i,'example',prior));m=r['messages'];assert r['model']=='example' and r['seed']==meta['seed'] and r['max_tokens']==meta['cap'] and r['temperature']==0 and r['top_p']==1 and r['stream'] is False and r['reasoning_effort']=='high' and meta['warmup']==(i==0) and i==meta['index']
            assert set(r)==set('messages model seed max_tokens temperature top_p stream reasoning_effort'.split())
            if i and s=='core':assert [x['content'] for x in m]==[core['system'],core['items'][i-1]['prompt']]
            if i and s in keys:
                row=keys[s][i-1];assert row['i']==i and row['messages_sha256']==sha(json.dumps(m,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
            prior.append('');n+=1
        if s in ('desk','hard','recover'):
            result=grade.grade(s,prior);assert result['summary']['points']==0
    assert n==97 and len(core['items'])==15 and len(keys['reserve'])==5 and len(keys['duel'])==10
    for item in core['items']:assert core_grade.grade(item,'','length')['status']=='capped'
    by_id={v['id']:v for v in core['items']}
    for case,field in [('finance-compound-frequency','diff'),('longcontext-net-margin','margin_pct'),('finance-put-selling','strike')]:
        item=by_id[case];good=json.dumps(item['gold'],separators=(',',':'))
        amount=item['gold']['assignment']['strike'] if field=='strike' else item['gold'][field]
        pair=json.dumps(field)+':';quoted=pair+json.dumps(amount)
        assert good.count(quoted)==1
        result=lambda text:core_grade.grade(item,text,'stop')
        assert result(good)['status']=='graded' and result(good)['score']==1
        wrong=result(good.replace(quoted,pair+'"0.00"'))
        assert wrong['status']=='graded' and wrong['score']<1
        for token in (amount,'0','true','null'):
            bad=result(good.replace(quoted,pair+token))
            assert bad['status']=='review' and bad['score'] is None
    numeric='{"monthly":20096.61,"annual":19671.51,"diff":425.10}'
    assert core_grade.grade(by_id['finance-compound-frequency'],numeric,'stop')['status']=='review'
    print('PASS: request imports isolated; money, percentage and assignment strike string contracts.')
    for a,expected in [('{"fetch":"agenda"}','Fetched:'),('','No data retrieved.')]:
        r=json.loads(battery.body('recover',2,'example',['',a]));assert r['messages'][-1]['content'].startswith(expected)
    for i in range(6):
        r=fresh_body(i,'example');assert r['temperature']==0 and r['seed']==15160001+i and r['max_tokens']==16000
        assert fresh_body(i+6,'example')==dict(r,temperature=1)
    print('PASS: 97 schedule entries, simulator branches, empty-answer controls, core caps, reviewer-key alignment, 12 fresh scored request templates.')
def followup():
    import t1_inputs as t, selected, grade
    p=read('protocol.json')
    assert sha((D/'battery.py').read_bytes())==p['generator_sha256']
    assert sha((D/'grade.py').read_bytes())==p['grader_sha256']
    assert list(t.SEEDS)==p['pass_base_seeds']
    expected=[(q['suite'],j,q['cap']) for q in p['order_per_pass'] for j in q['indices']]
    assert len(expected)==8 and t.COUNT==41 and battery.orders[0][1]=='calendar'
    assert all(q['case']==battery.STUDY['orders'][0][q['indices'][0]-1] for q in p['order_per_pass'][1:])
    seeds=set()
    for i in range(t.COUNT):
        rep,k=divmod(i-1,8)
        s,j,cap=expected[k] if i else ('hard',0,16000)
        seed=p['pass_base_seeds'][rep]+k+1 if i else p['warmup']['seed']
        assert seed not in seeds;seeds.add(seed)
        for fetch in ('{"fetch":"agenda"}','{"fetch":"inbox"}',''):
            history=[fetch,'{}'][:k] if s=='desk' else []
            raw=t.sample('selected',i,'offline',['DO_NOT_CARRY']*(i-len(history))+history)
            assert b'DO_NOT_CARRY' not in raw
            base=json.loads(battery.body(s,j,'offline',['']*(j-len(history))+history))
            assert json.loads(raw)==dict(base,temperature=1,seed=seed,max_tokens=cap)
            assert t.timeout('selected',i)==(600 if s=='desk' else 1500)
            if s=='desk' and k:assert (b'Fetched:' in raw)==(fetch=='{"fetch":"agenda"}')
    blank=selected.score(['']*41)
    assert len(blank)==30 and all(not r['complete'] and r['points']==0 for r in blank)
    assert [i for r in blank for i in r['indices']]==list(range(1,41))
    assert [r['case'] for r in blank]==[q['suite']+'.'+q['case'] for q in p['order_per_pass']]*5
    answers=['']*41;answers[1]='{"fetch":"agenda"}';answers[4]=json.dumps(grade.gold['calendar'])
    first=selected.score(answers);assert first[0]['points']==1 and first[1]['points']==4 and not any(r['points'] for r in first[2:])
    for s in ('duel','core','reserve','recover','speed'):
        for i in range(battery.SUITES[s]):
            base=json.loads(battery.body(s,i,'offline',['']*i))
            if s=='core' and i:base['seed']=p['legacy_controls']['core_common_primary_T1_seed']
            assert json.loads(t.sample(s,i,'offline',['']*i))==dict(base,temperature=1)
    print('PASS: selected seeds, branch isolation, scoring, T1 controls. No inference.')
if __name__=='__main__':test();followup()
