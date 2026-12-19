"""Local scoring only. Keep separate from the request builder. Never execute answers."""
import grade


def score(answers):
    """Supply one warmup and 40 visible strings. Use '' for confirmed non-delivery."""
    if type(answers) is not list or len(answers)!=41 or any(type(s) is not str for s in answers):
        raise ValueError('expected 41 visible strings including warmup')
    if not __debug__:raise RuntimeError('assertions required')
    rows=[]
    for rep in range(5):
        i=1+8*rep
        episode=answers[i:i+3]
        r=grade._desk_grade('calendar',episode)
        rows.append(dict(repeat=rep+1,case='desk.calendar',indices=list(range(i,i+3)),points=r['checks'],complete=all(x.strip() for x in episode),detail=r))
        for j,task in enumerate(('calendar','storage','journal','files','queue'),start=i+3):
            delivered=bool(answers[j].strip())
            r=grade._hard_grade(task,answers[j],delivered=delivered)
            rows.append(dict(repeat=rep+1,case='hard.'+task,indices=[j],points=r['score'],complete=delivered,detail=r))
    return rows
