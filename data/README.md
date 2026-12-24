# Dataset card · Synthetic replacement requests

## Scope and origin

Group 234 constructed 16 Chinese customer requests for controlled tests of an after-sales agent. The records contain fictional cup and bottle orders, internal identifiers and scoring goals. No customer database was used. No physical shipment, payment or account change took place. The 12,160 episodes reuse these 16 inputs. They are not 12,160 unique customers.

[Canonical task list](tasks.json) · [Study 1 traces](../logs/study1.jsonl.gz) · [Study 2 traces](../logs/study2.jsonl.gz)

## Task schema and splits

Each record contains an ID, split tag, Chinese user request, seeded orders and evaluation goal. Orders specify ownership, shipment, time eligibility, product and quantity. Multi-item orders have an items array. A positive history value seeds a completed ticket for the first item. The goal holds the desired ticket count and optionally a quantity and item. Without an explicit item, the first order item is the target. Only the evaluator receives the goal.

| IDs | Cases | Purpose |
|---|---:|---|
| S01–S08 | 8 | Development cases including partial orders, quantity limits, shipment and time eligibility |
| H01–H04 | 4 | Initially reserved wording and product changes, overclaim and zero quantity |
| X01–X04 | 4 | Mixed order, scripted color clarification and two prior-claim boundaries |

Ten tasks require a ticket. Six require refusal. H labels are historical. All 16 tasks informed the follow-up design and none remains an independent holdout for Study 2. X02 supplies a fixed answer about a white cup only if the agent asks using the expected ASK marker and a clarification keyword. The user simulator can therefore miss a reasonable natural-language question.

## Conditions and measurement

The ten assigned conditions are normal operation, one or two read timeouts, a pre-write or post-write timeout, simulated argument rejection, a verification timeout, an invisible first ticket read, a pending ticket and persistent write timeouts. A task may finish without reaching an assigned fault. Ticket visibility advances on reads. The simulated argument rejection can occur on a valid submission. It cannot establish genuine parameter repair.

A log entry holds round, job (task, condition, strategy, protection), conversation, API token counts, final reply, trace and final tickets. Each trace step includes arguments, result, before/after snapshots and fault injection status. Each episode starts from a new database. OLD denotes seeded history. The comparison log also counts blocked calls. Compressed JSON Lines can be streamed with Python gzip.open in text mode and UTF-8.

In the episode CSVs, create is the task goal, idem is the backend uniqueness switch, injected records any injected fault and secondary records a second injection in selected compound conditions. State checks the final tickets after pending settlement. Strict success adds label, ID and clarification checks. Duplicate counts episodes with multiple new tickets. Failure labels are mutually exclusive in priority order: duplicate, missing, unwanted, wrong content, response or clarification. Calls count actual tool executions. Tokens are reported input plus output tokens across model turns. Neither monetary cost nor response time is inferred.

## Intended use and limits

The intended use is course evaluation and replication. Do not estimate real incident rates or deploy a fulfillment policy from these data. The simulator has one language, a few products, one scripted clarification and one model alias. Ground truth is rule-based. The scorer does not check every factual claim in a reply. Outputs may contain incorrect statements.

## Access and rights

The files are included for inspection and reproduction. The authors have not specified a separate open-data license. Public availability alone does not grant unrestricted redistribution. Check applicable provider terms for generated replies and retain the original notices on the course style file.
