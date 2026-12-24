from experiment import jobs,read
from evaluate import score,cases,save,group
from agent import Runtime,Budget
from collections import Counter
def stress():
    class Fake:
        def __init__(self,k):
            self.k=k
            self.writes=0
        def call(self,name,a):
            if name=='create_ticket':
                self.writes+=1
                return dict(error='TIMEOUT')
            if self.k:
                self.k-=1
                return dict(found=False)
            return dict(found=True,tickets=[dict(status='registered',ticket_id='TK-001')])
    for k in range(4):
        fake=Fake(k)
        Budget(fake,True).run('create_ticket',dict(request_id='X'))
        print('hidden reads',k,'writes',fake.writes)
        assert fake.writes==(1 if k<2 else 2)
def audit():
    result=[]
    seen=set()
    for r in read():
        j=tuple(r['job'])
        key=(r['round'],j)
        assert key not in seen
        seen.add(key)
        id,f,s,on=j
        rt=Runtime(cases[id],on,f,'REQ-'+id[:3])
        try:
            for t in r['trace']:
                assert rt.call(t['tool'],t['args'])==t['result'] and rt.trace[-1]==t
            rt.settle()
            assert rt.tickets()==r['tickets']
        finally:rt.db.close()
        assert len(r['usage'])<=10 and len(r['trace'])<=12
        result.append(dict(round=r['round'],blocked=r['blocked'],**score(r)))
    assert seen==set(jobs),len(seen)
    save('episodes',result)
    save('conditions',group(result,'create','strategy','idem','fault'))
    table=[]
    for c in [1,0,None]:
        for i in [0,1,None]:
            for s in ['autonomous','bounded']:
                a=[r for r in result if r['strategy']==s and (i==None or i==r['idem']) and (c==None or r['create']==c)]
                def total(k):return sum(r[k] for r in a)
                ok=total('success')
                tr=[r for r in a if r['injected']]
                table.append(dict(create=c,idem=i,strategy=s,n=len(a),success=ok,rate=round(ok/len(a),4),state=total('state'),duplicates=total('duplicate'),injected=len(tr),recovered=sum(t['success'] for t in tr),calls_per_success=round(total('calls')/ok,2),tokens_per_success=round(total('tokens')/ok,1),blocked=total('blocked')))
                print(c,i,s,len(a),ok,total('duplicate'),round(total('calls')/ok,2),round(total('tokens')/ok))
    save('summary',table)
    pairs={}
    for r in result:
        pairs.setdefault((r['round'],r['case'],r['fault'],r['idem']),{})[r['strategy']]=r['success']
    print(Counter((p['autonomous'],p['bounded']) for p in pairs.values()))
if __name__=='__main__':
    stress()
    audit()

