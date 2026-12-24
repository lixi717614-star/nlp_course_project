from concurrent.futures import ThreadPoolExecutor,as_completed
import random,sys,json,itertools
from pathlib import Path
from agent import CASES,FAULTS,STRATEGIES,episode,api

JOBS=list(itertools.product([c['id'] for c in CASES],FAULTS,STRATEGIES,[True,False]))
random.Random(42).shuffle(JOBS)
def load():
    path=Path('runs.jsonl')
    return {tuple(r['job']):r for r in map(json.loads,path.read_text(encoding='utf8').splitlines())} if path.exists() else {}

if __name__=='__main__':
    done=load()
    jobs=[j for j in JOBS if j not in done]
    if 'pilot' in sys.argv:
        jobs=jobs[:5]
    print(len(jobs),flush=True)
    with ThreadPoolExecutor(24) as pool,open('runs.jsonl','a',encoding='utf8') as log:
        for i in range(0,len(jobs),96):
            balance=api('user/balance')['balance_infos'][0]['total_balance']
            print('balance',balance,flush=True)
            if float(balance)<2:
                break
            batch={pool.submit(episode,j):j for j in jobs[i:i+96]}
            stop=False
            for fut in as_completed(batch):
                if fut.cancelled():
                    continue
                try:
                    r=fut.result()
                except Exception as e:
                    print('failed',batch[fut],type(e).__name__,str(e)[:50],flush=True)
                    if str(e) in ('API 400','API 401','API 402','API 403'):
                        stop=True
                        for other in batch:
                            other.cancel()
                    continue
                print(json.dumps(r,ensure_ascii=False),file=log,flush=True)
                done[tuple(r['job'])]=r
                if len(done)%20==0 or len(jobs)<=5:
                    print(len(done),r['answer'][:60],flush=True)
            if stop:
                break
    print('complete',len(done),len(JOBS))

