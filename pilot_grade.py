import json
from pilot_keys import ans as answers

def uniq(pairs):
 if len(dict(pairs))!=len(pairs):raise ValueError('duplicate key')
 return dict(pairs)
def eq(x,y):return type(x)==type(y) and (len(x)==len(y) and all(eq(a,b) for a,b in zip(x,y)) if type(x)==list else x==y)
def grade(name,text,finish):
 g=answers[name];bits=dict.fromkeys(g,False)
 if finish=='length':return 'capped',bits
 assert finish=='stop'
 if not text.strip():return 'empty',bits
 try:
  v=json.loads(text,object_pairs_hook=uniq,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
  if type(v)!=dict or set(v)!=set(g):raise ValueError('fields')
 except (TypeError,ValueError,RecursionError,OverflowError):return 'format',bits
 bits={k:eq(v[k],g[k]) for k in g};return ('correct' if all(bits.values()) else 'partial' if any(bits.values()) else 'zero'),bits
def tests():
 for name,g in answers.items():
  text=json.dumps(g);assert grade(name,text,'stop')[0]=='correct' and grade(name,text,'length')[0]=='capped'
  for k in g:
   changed=dict(g);changed[k]=False;assert sum(grade(name,json.dumps(changed),'stop')[1].values())==3
  for s in ['```'+text+'```','null',text[:-1]+',"extra":0}',text[:-1]+','+json.dumps(k)+':0}',text+' junk']:
   assert grade(name,s,'stop')[0]=='format'
 assert not eq([True],[1]) and not eq(1.0,1) and grade('queue','','stop')[0]=='empty'
 print('Scorer checks passed for all',len(answers),'keys and malformed/capped controls')
