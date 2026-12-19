"""Request-only companion to battery.py. Inputs are visible final strings, not raw responses."""
import json
import battery as base

SEEDS = (15170100, 15170200, 15170300, 15170400, 15170500)
SELECT = (('desk',4),('desk',5),('desk',6),('hard',1),('hard',4),('hard',3),('hard',5),('hard',2))
COUNT = 1 + len(SEEDS)*len(SELECT)


def sample(suite,i,model,prior):
    if type(suite) is not str or suite not in ('selected','duel','core','reserve','recover','speed'):
        raise ValueError('suite')
    if type(i) is not int or not 0 <= i < (COUNT if suite=='selected' else base.SUITES[suite]):
        raise ValueError('index')
    if type(prior) is not list or len(prior)!=i or any(type(a) is not str for a in prior):
        raise ValueError('prior')
    if suite=='selected':
        if not i:
            source,j,history,seed='hard',0,[],15170000
        else:
            p,k=divmod(i-1,len(SELECT))
            source,j=SELECT[k]
            history=['']*4+prior[i-k:i] if source=='desk' else ['']*j
            seed=SEEDS[p]+k+1
        r=json.loads(base.body(source,j,model,history))
        r['seed']=seed
    else:
        r=json.loads(base.body(suite,i,model,prior))
        if i and suite=='core':r['seed']=14797467
    r['temperature']=1
    return base.encode(r).encode('utf-8')


def timeout(suite,i):
    if suite in ('recover','speed') or (suite=='selected' and i>0 and (i-1)%8<3):return 600
    return 1500
