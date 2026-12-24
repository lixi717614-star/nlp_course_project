"""Repack fresh experiments separately. Run after both grids are complete."""
import gzip,json
from pathlib import Path
root=Path(__file__).resolve().parent
dest=root/'live_logs'
dest.mkdir(exist_ok=True)
for study,paths in enumerate((['study1/runs.jsonl']+[f'study1/round{i}.jsonl' for i in range(2,9)],['study2/paired.jsonl']),1):
    tmp=dest/f'study{study}.tmp'
    with gzip.open(tmp,'wt',encoding='utf8') as out:
        for n,p in enumerate(paths,1):
            with (root/p).open(encoding='utf8') as f:
                for line in f:
                    row=json.loads(line)
                    row.setdefault('round',n)
                    print(json.dumps(row,ensure_ascii=False),file=out)
    tmp.replace(dest/f'study{study}.jsonl.gz')
