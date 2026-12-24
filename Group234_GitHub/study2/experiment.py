from run_all import JOBS,episode,api,json,random,Path,ThreadPoolExecutor,as_completed
from itertools import product
path=Path('paired.jsonl')
def read():
    if path.exists():
        with path.open(encoding='utf8') as fp:
            for line in fp: yield json.loads(line)
jobs=list(product(range(1,4),JOBS))
if __name__=='__main__':
    done={(r['round'],tuple(r['job'])) for r in read()}
    with ThreadPoolExecutor(64) as pool,path.open('a',encoding='utf8') as fp:
        for n in range(1,4):
            left=[j for i,j in jobs if i==n and (i,j) not in done]
            random.Random(n).shuffle(left)
            if not left: continue
            print(n,api('user/balance')['balance_infos'],flush=True)
            batch={pool.submit(episode,j):j for j in left}
            for fut in as_completed(batch):
                try:r=fut.result()
                except Exception as e:
                    print(type(e).__name__,str(e)[:30],flush=True)
                    if str(e) in ('API 401','API 402'):
                        for x in batch:x.cancel()
                        raise SystemExit
                    continue
                r['round']=n
                print(json.dumps(r,ensure_ascii=False),file=fp,flush=True)
                done.add((n,tuple(r['job'])))
                if len(done)%100==0:print(len(done),flush=True)

