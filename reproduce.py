"""Replay both experiments offline with Python 3.10+. No model or network."""
from pathlib import Path
import csv, gzip, json, subprocess, sys
from collections import Counter
root = Path(__file__).resolve().parent
live = '--live' in sys.argv
dest = root / ('live_results' if live else 'results')
dest.mkdir(exist_ok=True)

def write(name, rows):
    with (dest / (name+'.csv')).open('w',encoding='utf-8',newline='') as fp:
        wr = csv.DictWriter(fp,fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)

def replay(i):
    sys.path.insert(0,str(root / ('study'+i)))
    from agent import Runtime, CASES
    from run_all import JOBS
    from evaluate import score, cases
    if json.loads(json.dumps(CASES))!=json.loads((root/'data/tasks.json').read_text(encoding='utf8')):
        raise ValueError('Task source mismatch')
    keys=set()
    rows=[]
    with gzip.open(root/('live_logs' if live else 'logs')/f'study{i}.jsonl.gz','rt',encoding='utf-8') as fp:
        for line in fp:
            r=json.loads(line)
            job=tuple(r['job'])
            key=(r['round'],job)
            if key in keys: raise ValueError(key)
            keys.add(key)
            case,fault,strategy,on=job
            rt=Runtime(cases[case],on,fault,'REQ-'+case[:3])
            try:
                for t in r['trace']:
                    rt.call(t['tool'],t['args'])
                    if rt.trace[-1]!=t: raise ValueError(('Bad trace', key))
                rt.settle()
                if rt.tickets()!=r['tickets']: raise ValueError(('Bad state',key))
            finally:
                rt.db.close()
            x=score(r)
            if len(r['usage'])>10 or (i=='2' and x['calls']>12): raise ValueError(key)
            if x['success']: reason='success'
            elif x['duplicate']: reason='duplicate'
            elif x['create'] and not x['writes']: reason='missing'
            elif not x['create'] and x['writes']: reason='unwanted'
            elif not x['state']: reason='wrong_content'
            else: reason='response_or_clarification'
            rows.append(dict(round=r['round'],**x,reason=reason))
    if keys!={(n,j) for n in range(1,9 if i=='1' else 4) for j in JOBS}:
        raise ValueError('Incomplete grid')
    rows.sort(key=lambda x:tuple(x[k] for k in ['round','case','fault','strategy','idem']))
    write('study'+i,rows)
    print('Study',i,len(rows),'episodes;',sum(r['calls'] for r in rows),'tool calls replayed')

def table(a,tag,s):
    n=len(a)
    def add(k):return sum(int(r[k]) for r in a)
    ok=add('success')
    triggered=add('injected')
    recovered=sum(int(r['success']) for r in a if int(r['injected']))
    return dict(subset=tag,strategy=s,n=n,success=ok,percent=f'{100*ok/n:.2f}',
        correct_state=add('state'),duplicates=add('duplicate'),triggered=triggered,
        recovered=recovered,recovery_pct=f'{100*recovered/triggered:.2f}' if triggered else '',
        tools_per_success=f"{add('calls')/ok:.2f}" if ok else '',
        tokens_per_success=f"{add('tokens')/ok:.1f}" if ok else '')

def summarize():
    def read(i):
        with (dest/f'study{i}.csv').open(encoding='utf8') as f:return list(csv.DictReader(f))
    a,b=read(1),read(2)
    main=[]; failure=[]; extra=[]
    for s in ('autonomous','bounded'):
        rows=[r for r in b if r['strategy']==s]
        main.append(table(rows,'all',s))
        failure.append(dict(strategy=s,**{k:sum(r['reason']==k for r in rows) for k in
            ['duplicate','missing','unwanted','wrong_content','response_or_clarification','success']}))
        for tag,f in [('create',lambda r:r['create']=='1'),('refuse',lambda r:r['create']=='0'),
                      ('off',lambda r:r['idem']=='0'),('on',lambda r:r['idem']=='1'),
                      ('legacy_H',lambda r:r['case'].startswith('H')),
                      ('no_stale',lambda r:r['fault']!='stale_read'),
                      ('stale_create_off',lambda r:r['fault']=='stale_read' and r['create']=='1' and r['idem']=='0')]:
            extra.append(table([r for r in rows if f(r)],tag,s))
    screen=[]
    for s in ('plain','autonomous','retry','recover'):
        for on in '01':
            g=[r for r in a if r['strategy']==s and r['create']=='1' and r['idem']==on]
            for f in ['all','after','stale_read']:
                screen.append(table([r for r in g if f=='all' or r['fault']==f],f+'_idem'+on,s))
    for name,rows in [('main',main),('failures',failure),('slices',extra),('screen',screen)]:write(name,rows)
    for r in main: print(r)
    for r in failure: print(r)
    print('Study 1 duplicate episodes by protection',Counter(r['idem'] for r in a if r['duplicate']=='1'))
    print('Output',dest/'main.csv')

if __name__=='__main__':
    if sys.argv[1:] in ([],['--live']):
        for i in ['1','2']:
            subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),i]+(['--live'] if live else []),check=True)
        summarize()
    else:replay(sys.argv[1])


