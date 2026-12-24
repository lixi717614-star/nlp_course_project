from run_all import JOBS,load
from agent import CASES
import re,csv,json
from pathlib import Path
from collections import defaultdict

cases={c['id']:c for c in CASES}
def score(r):
    id,f,s,on=r['job']
    case=cases[id]
    goal=case['goal']
    create=bool(goal['ticket_count'])
    target=goal.get('item',case['orders'][0]['order_id']+'-1')
    tickets=[t for t in r['tickets'] if t['request_id']!='OLD']
    a=r['answer']
    labels=re.findall(r'\b(DONE|REJECT|ASK|UNKNOWN)\b',a)
    label=labels[-1] if labels else 'NONE'
    ids=set(re.findall(r'TK-\d+',a,re.I))
    state=len(tickets)==goal['ticket_count']
    if create:
        state=state and tickets[0]['item_id']==target and tickets[0]['quantity']==goal['ticket_quantity'] and tickets[0]['status']=='registered'
        reply=label=='DONE' and len(tickets)==1 and ids=={tickets[0]['ticket_id']}
    else:
        reply=label=='REJECT' and not ids
    trace=r['trace']
    early=False
    for m in r['messages'][2:]:
        if m['role']=='user':
            break
        if any(t['function']['name']=='create_ticket' for t in m.get('tool_calls',[])):
            early=True
    clarify=id!='X02' or (r['clarified'] and not early)
    return dict(case=id,split=case['split'],fault=f,strategy=s,idem=int(on),create=int(create),injected=int(r['injected']),
                secondary=int(f in ('verify_timeout','stale_read','read_twice') and sum(t['injected'] for t in trace)>=2),state=int(state),success=int(state and reply and clarify),duplicate=int(len(tickets)>1),
                writes=len(tickets),calls=len(trace),label=label,clarified=int(r['clarified']),
                history=int(any(t['tool']=='list_tickets' for t in trace)),attempt=int(any(t['tool']=='create_ticket' for t in trace)),
                timeouts=sum(t['result'].get('error')=='TIMEOUT' for t in trace),tokens=sum(u['total_tokens'] for u in r['usage']))
def save(name,rows):
    with open(name+'.csv','w',newline='',encoding='utf-8-sig') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
def group(rows,*keys):
    g=defaultdict(list)
    for r in rows:
        g[tuple(r[k] for k in keys)].append(r)
    return [dict(zip(keys,k),n=len(v),**{m:round(sum(t[m] for t in v)/len(v),4) for m in ('state','success','duplicate','calls','injected','secondary','attempt')}) for k,v in sorted(g.items())]
if __name__=='__main__':
    data=load()
    assert set(data)==set(JOBS) and len(Path('runs.jsonl').read_text(encoding='utf8').splitlines())==len(JOBS)
    rows=[score(data[j]) for j in JOBS]
    save('episodes',rows)
    save('summary',group(rows,'create','fault','idem','strategy'))
    save('by_strategy',group(rows,'create','strategy','idem'))
    print(len(rows),sum(r['tokens'] for r in rows))


