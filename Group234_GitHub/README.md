# One Missing Cup, Two Tickets?

Should a support agent retry a request after a timeout and an empty lookup? With the same model, prompt and call limits, bounded verification raised strict success from **70.31% to 77.29%** and cut duplicate episodes from **29 to 0**. The result covers 960 runs per group on the same 16 synthetic tasks. In a separate simulator probe, two consecutive stale reads still caused a duplicate.

[Paper](report/main.pdf) · [LaTeX](report/main.tex) · [Dataset card](data/README.md) · [16 tasks](data/tasks.json) · [Main table](results/main.csv) · [Failure classes](results/failures.csv) · [Controller](study2/agent.py)

## Reproduce the main table with one command

From the extracted repository root, use Python 3.10 or newer.

```bash
python reproduce.py
```

This command uses the Python standard library. No API key, paid calls, network or GPU are needed. It reads both compressed logs, checks the configuration grid, reconstructs each SQLite store, and replays **56,692 tool calls**. It checks returned values and snapshots before scoring the stored model replies. It overwrites the derived CSV files under `results/`. A trace mismatch, missing job or duplicate job stops the run. Replaying the recorded actions does not generate fresh model answers.

## Main comparison

Both arms used the same autonomous prompt with DeepSeek Flash. The bounded arm adds code to retry order lookups, verify uncertain writes and limit re-submission. Each episode allowed up to 10 model turns and 12 tool calls, including automatic checks.

| Study 2 metric | Autonomous | Bounded |
|---|---:|---:|
| Strict success | 675/960 (70.31%) | 742/960 (77.29%) |
| Correct database state | 853/960 | 892/960 |
| Success after a triggered fault | 459/609 (75.37%) | 513/611 (83.96%) |
| Episodes with duplicate tickets | 29 | 0 |
| Tool calls per success | 7.00 | 7.01 |
| Tokens per success | 7,390.5 | 5,641.2 |

A saved ticket can be temporarily invisible. After a write timeout the controller checks the same request ID up to three times. It will resubmit once only after two explicit misses. A lookup timeout supplies no evidence of absence. For production, keep database uniqueness protection.

The 67 additional successes include 39 on creation tasks and 28 on refusal tasks. Both arms avoided unwanted writes in 358/360 refusal trials. The refusal gain reflects the response checks in aggregate. All 29 autonomous duplicates arose with a stale first read and database protection off. Removing the entire stale-read condition leaves 622 versus 664 strict successes out of 864 per arm. See [subgroups](results/slices.csv).

## Two studies, different denominators

- **Study 1** tested four prompts under two backend settings, ten conditions and 16 tasks, eight times each. The [screening table](results/screen.csv) focuses on the ten creation tasks. With protection off, the verify-first prompt caused 0/80 duplicates with accurate reads after a lost response and 78/80 under a stale first read. Each prompt shares a turn limit. There is no independent tool cap in this study.
- **Study 2** resampled the autonomous arm and compared it with bounded verification over three rounds, including all six refusal tasks. Its 1,920 episodes are separate from the 10,240 screening episodes. The second study reused the development tasks. Counts are descriptive, and the design cannot isolate each component's effect.

## Files and checks

| Path | Purpose |
|---|---|
| [study1](study1/) and [study2](study2/) | Standalone Python implementations with prompts, tool schemas, SQLite, faults, and scoring. The first 12 cases live in each cases.json. Each agent.py adds four more. |
| [logs](logs/) | Compressed synthetic replay records, one JSON object per episode. |
| [results](results/) | Episode-level scores, the main comparison, screening results, failure counts and stratified analyses. |
| [report](report/) | Public paper and course style. Compile main.tex with XeLaTeX. |

`python study1/test_v4.py` runs seven offline tests. For the boundary probe, run `python -c "import sys; sys.path.insert(0,'study2'); from analyze import stress; stress()"` in the root. With zero to three consecutive hidden reads the expected write counts are 1, 1, 2 and 2.

For the two trajectories in Figure 1, filter [Study 2 logs](logs/study2.jsonl.gz) by round 2, case prefix S01, fault `stale_read` and idempotency false. The X03 failure in the paper uses round 3, `invalid`, `bounded`, protection off.

## Optional live runs incur API charges

The archive above is sufficient for every report table. For new sampling use a separate working copy, install `python -m pip install -r requirements.txt` and supply `DEEPSEEK_API_KEY` through the process environment. Do not commit credentials. Both runners use concurrent paid requests. Check quotas and adjust concurrency before running.

- Inside `study1/`, run `python run_all.py` followed by `python repeat.py`. The drivers write runs.jsonl and round2.jsonl through round8.jsonl.
- Inside `study2/`, run `python experiment.py`, then `python analyze.py` once the grid is complete. The driver writes paired.jsonl.
- Run `python archive_live.py` from the root to create a separate `live_logs/` directory, then `python reproduce.py --live` for `live_results/`. The included logs and paper tables stay unchanged.

Model alias `deepseek-flash`, temperature 0.7, thinking disabled, 400 output tokens per turn. Model sampling is unseeded. Grid shuffles use 42, then 42 + round for Study 1 subsequent rounds and round number for Study 2 after the initial shuffle. Only completed episodes are scored. Live reruns can differ. No weights were trained or released.

## People and tools

Group 234, CUHK-Shenzhen NLP course, Track A4. Xi Li led scenario design and Zihao Huang led implementation. We jointly directed the study and interpreted the results. We used OpenAI Codex for design exploration, parts of the implementation, experiment execution, log analysis, figures and writing assistance. DeepSeek Flash was the evaluated model. The [report](report/main.pdf) describes the scoring limitations and division of work.
