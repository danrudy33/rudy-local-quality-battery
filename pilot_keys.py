import itertools as it,collections as co,json
ans={}
def travel(data,cap,req,conf,tax):
 best=[]
 def visit(p,t,v,seen,last):
  if len(seen)==3:best.append((-v,t,p))
  for k,(m,w,g) in data.items():
   if k in p or g==last or (k in req and req[k] not in p) or set(conf)<=set(k+p):continue
   cost=t+m+(tax[1] if {last,g}==set(tax[0]) else 0)
   if cost<=cap:visit(p+k,cost,v+w,seen|{g},g)
 visit('',0,0,set(),None);return min(best)
for name,raw,limits,req,pair,tax in [('workshop','13 18 X,9 12 Y,7 10 Z,16 27 X,14 23 Y,10 17 Z,8 12 X,11 19 Y',(54,47),{'D':'B','F':'A'},'EH',('XZ',3)),('queue','17 19 A,16 15 A,18 26 M,9 9 L,23 30 A,12 17 M,12 18 L,20 28 M,8 9 A,11 16 L,10 13 M,16 21 A',(72,66),{'E':'A','F':'D'},'HC',('AM',2))]:
 data={chr(i+65):(int(a),int(b),c) for i,(a,b,c) in enumerate(x.split() for x in raw.split(','))};
 if name=='queue':del data['G']
 (v,t,p),(v2,_,_)= [travel(data,cap,req,pair,tax) for cap in limits];ans[name]=dict(order=p,benefit=-v,minutes=t,short=-v2) if name=='workshop' else dict(order=p,value=-v,minutes=t,short_value=-v2)
def subsets(n):
 for mask in range(1,2**n):yield [k for k in range(n) if (mask>>k)&1],''.join(chr(k+65) for k in range(n) if (mask>>k)&1)
opts=[]
for ix,names in subsets(10):
 s=set(names)
 if ('D' in s and 'A' not in s) or ('F' in s and 'H' not in s) or set('GB')<=s or not s.intersection('CI') or len(s.intersection('EJ'))!=1:continue
 g,t,v=[sum(l[i] for i in ix) for l in ([4,8,7,11,6,5,9,3,4,7],[3,5,9,8,4,7,6,4,6,5],[6,14,18,24,13,15,20,8,11,12])];g-=2*(set('HI')<=s)
 if g<=32 and t<=26:opts.append((-v,g,t,names))
v,g,t,ids=min(opts);ans['backup']=dict(ids=ids,value=-v,gb=g,minutes=t)
opts=[];start=[0,5,18,23,34,42,49,56,63,77,73,89];end=[18,21,32,41,48,54,61,72,76,89,85,98];vs=[19,25,17,27,21,16,22,25,23,12,20,16];ls='XYXZYZYXZYXY'
for ix,s in subsets(12):
 if ('H' in s and 'C' not in s) or set('DI')<=set(s):continue
 ix.sort(key=start.__getitem__);edges=list(zip(ix,ix[1:]));changes=sum(ls[i]!=ls[j] for i,j in edges)
 if 1<=changes<=2 and all(end[i]+4*(ls[i]!=ls[j])<=start[j] for i,j in edges):opts.append((-sum(vs[i] for i in ix),changes,''.join(chr(i+65) for i in ix),end[ix[-1]]))
v,ch,p,_=min(opts);ans['rooms']=dict(order=p,points=-v,changes=ch,early=-min(x for x in opts if x[-1]<=85)[0]);opts=[]
w=[[0,8,11,14,7,12],[8,0,6,12,5,13],[11,6,0,7,9,6],[14,12,7,0,8,5],[7,5,9,8,0,10],[12,13,6,5,10,0]]
for k in range(1,6):
 for r in it.permutations(range(1,6),k):
  if not set(r).intersection([2,4]) or (5 in r and 1 not in r[:r.index(5)]):continue
  prev=t=v=0;starts=[]
  for i in r:
   a,z,d,y=[(5,29,6,8),(17,43,9,14),(24,55,8,15),(0,42,7,11),(34,60,6,12)][i-1];t=max(a,t+w[prev][i]);starts.append(t);t+=d;v+=y;prev=i
   if t>z:break
  else:
   t+=w[prev][0]
   if t<=70:opts.append((-v,t,''.join(chr(i+64) for i in r),starts))
v,t,p,starts=min(opts);ans['errands']=dict(route=p,reward=-v,home=t,starts=starts)
# Highest revision c2 void supersedes c1. Only b2, f1 and h1 remain sales.
sa=[3*575,7*650,3*640];fee=sum((x+39)//40+19 for x in sa);ans['ledger']=dict(cash=46000-7*330-3*370-4*355+sum(sa)-575-fee,units=8+7+3+4-3-7-3+1,fees=fee,gross=sum(sa))
assert ans['ledger']==dict(cash=48517,units=10,fees=263,gross=8195)
opts=[]
for i,t,g,c in [('A',35,'X',170),('B',85,'Y',120),('C',85,'X',100),('D',120,'Y',85)]:
 for j,u,a,h,k in [('E',105,190,'X',155),('F',135,255,'Y',145),('G',165,295,'X',130),('H',180,300,'Y',160),('I',190,315,'X',85)]:
  if a<=300 and (45 if g==h else 75)<=u-t<=120:opts.append((c+k+18*(g!=h),a,i+j,u-t))
c,a,ij,l=min(opts);ans['connection']=dict(count=len(opts),pair=ij,dollars=c,layover=l)
states={};daily=[]
for day in range(5,13):
 for event in '5BenP 6IanP 7KaiS 7ZoeP 8UmaS 8EliS 9KaiP 9NoaP 9BenS 10EliR 10UmaP 11IanS 11UmaR 11EliP 12KaiR 12KaiS 12BenP'.split():
  if int(event[:-4])==day:states[event[-4:-1]]=(event[-1],day+4)
 if day>=8:
  pro,std=[sorted(x for x,(y,z) in states.items() if y==k and z>=day) for k in 'PS'];daily.append((len(pro)+len(std),13*len(pro)+7*len(std)))
ans['licenses']=dict(pro=pro,standard=std,cents=sum(x[1] for x in daily),peak=max(daily)[0]);cash=(4*210-75+3*160-2*115+2*130-95)*100-13*65;ans['rolls']=dict(cash=cash,contracts=5,realized=(210*3-75-230+160-95)*100-8*65,liquidated=cash-100*(100+2*180+2*65)-5*65)
cache={};ev='';hits=0
for token in 'A4 B3 C3 A D5 B A6 E4 D F3 E E11 E G6 A H2 G H4 I1 G'.split():
 k=token[0]
 if len(token)==1:
  if k in cache:hits+=1;cache[k]=cache.pop(k)
 elif int(token[1:])<=10:
  cache.pop(k,None);cache[k]=int(token[1:]);
  while sum(cache.values())>10:j=next(iter(cache));ev+=j;del cache[j]
ans['cache']=dict(hits=hits,evictions=ev,keys=''.join(cache),used=sum(cache.values()))
jobs=dict(zip('ABCDEFGH',[(0,8,1),(2,4,3),(3,2,4),(5,6,2),(9,3,3),(12,4,4),(18,3,1),(22,2,3)]));used=co.Counter();done={}
for t in range(45):
 ready=[(-p,a,k) for k,(a,d,p) in jobs.items() if a<=t and used[k]<d and not(k=='D' and t>=15)]
 if ready:
  k=min(ready)[2];used[k]+=1
  if used[k]==jobs[k][1]:done[k]=t+1
ans['batches']=dict(order=''.join(done),times=list(done.values()),wasted=used['D'] if 'D' not in done else 0,waits=sum(t-sum(jobs[k][:2]) for k,t in done.items()))
seen=set();late='';dups=0;mx=-1;bucket=[0]*4
for k,t,v in zip('abcdbefghijklmen',[7,12,8,15,12,10,14,22,17,19,26,29,21,25,10,31],[5,8,4,6,8,11,3,9,2,6,7,1,10,4,11,5]):
 if k in seen:dups+=1;continue
 seen.add(k)
 if t<mx-4:late+=k;continue
 mx=max(mx,t);bucket[t//10]+=v
ans['watermark']=dict(late=late,duplicates=dups,buckets=bucket,count=len(seen)-len(late))
def path(i=None,diff=0):
 f={};s=[]
 for k,d,dep in zip('ABCDEFGHIJ',[5,7,6,4,9,3,8,6,5,2],['','','A','AB','C','BD','CF','DE','GH','FI']):
  s.append(max((f[x] for x in dep),default=0));f[k]=s[-1]+max(1,d+(diff if k==i else 0))
 return f['J'],s
z,s=path();ans['paths']=dict(finish=z,starts=s,critical=''.join(k for k in 'ABCDEFGHIJ' if path(k,1)[0]>z),best=min(path(k,-3)[0] for k in 'ABCDEFGHIJ'))
if __name__=='__main__':print(json.dumps(ans,sort_keys=True))
