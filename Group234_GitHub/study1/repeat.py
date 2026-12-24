from run_all import *
from concurrent.futures import wait,FIRST_COMPLETED
def records():
    for n in range(1,9):
        path=Path('runs.jsonl' if n==1 else f'round{n}.jsonl')
        if path.exists():
            with path.open(encoding='utf8') as fp:
                for line in fp:
                    yield n,json.loads(line)
def main():
    done={(n,tuple(r['job'])) for n,r in records()}
    with ThreadPoolExecutor(72) as pool:
        for n in range(2,9):
            jobs=[j for j in JOBS if (n,j) not in done]
            if not jobs: continue
            random.Random(42+n).shuffle(jobs)
            balance=api('user/balance')['balance_infos'][0]['total_balance']
            print(n,len(jobs),balance,flush=True)
            if float(balance)<=0: break
            queue=iter(jobs)
            active={}
            stop=False
            with open(f'round{n}.jsonl','a',encoding='utf8') as log:
                while True:
                    while not stop and len(active)<72 and (job:=next(queue,None)):
                        active[pool.submit(episode,job)]=job
                    if not active: break
                    for fut in wait(active,return_when=FIRST_COMPLETED).done:
                        job=active.pop(fut)
                        try: r=fut.result()
                        except Exception as e:
                            print(n,job,type(e).__name__,str(e)[:40],flush=True)
                            if str(e) in ('API 400','API 401','API 402','API 403'): stop=True
                            continue
                        print(json.dumps(r,ensure_ascii=False),file=log,flush=True)
                        done.add((n,job))
                        if len(done)%100==0: print(len(done),flush=True)
            if stop: break
    print('complete',len(done))
if __name__=='__main__': main()
