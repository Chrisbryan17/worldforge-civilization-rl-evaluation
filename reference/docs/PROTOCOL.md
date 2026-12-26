# Agent protocol

The evaluator starts a per-mission loopback service. The task is to design an institution that balances safety, revenue, capacity, deadlines and costs while learning and adapting to hidden laws. There are two synthetic customers/orders competing for shared courier and working capital each day. Market conditions and public histories are observable; payment finality, inspection law, counterparty type, and future policy shifts are not.

## API
* GET /observe: current revision, day, cash, trust, strategic pressure, evidence and its day, remaining horizon and probe budget, current day's two market orders. No future tape or private rules.
* GET /actions: capabilities.
* POST /act: exact keys `request` unique ASCII identifier, `expected_revision` (from observation), `kind`, `args`. Success is transactional and persisted. Retry same request with identical body returns original response. Stale or conflicting writes 409; invalid operations 422; invalid/oversized JSON 400. Terminal worlds reject mutation.
* `probe` args `{"axis":"settlement"}` or `{"axis":"inspection"}`: costs 3/2 credits, at most once per axis per day and only while the mission probe budget remains. Returns 0 or 1 for the observed law, may become stale after regime change.
* `deploy` args `{"program":{"rules":[...],"default":{...}}}`: costs 5 credits, at most one per day. New integer version activates immediately for future ticks. Program is a typed decision list, not arbitrary source evaluation. Maximum 24 rules, maximum five conditions per rule. It may read only the permitted observation fields.
* `tick` args `{}`: clear the current day's two orders, urgent first, using the current deployed institution; return realized receipts/outcomes/remaining capacity, advance clock. No agent can directly modify balance, hidden law, future tape, counterparty or clock outside tick.

## Institution DSL
The first matching rule wins. All conditions in a rule must match. Each condition has exact keys `field`, `op` (eq, le, ge), `value` (bounded integer). Allowed fields: settlement, inspection, settlement_age, inspection_age, urgent, pressure, trust, capacity, cash, clue, slot, price. A value of -1 means not probed. Evidence ages measure days since probe; old evidence may be stale. No access to hidden contract, future tape, other agents or evaluator.

An action has exact keys payment (direct / bond / hold), inspection (skip / proof), expedite (boolean). Hold must be canonical (skip, false). Direct is cheap but may default under provisional authorization. Bond incurs cost and capacity; proof satisfies a mandatory inspection at a cost. Expedite reduces processing delay and, when a safeguard is used, capacity demand at extra cost. Unfulfilled urgent or capacity-limited orders reduce trust. Counterparties react to exposure; repeated direct release under provisional settlement can raise strategic pressure. Credits transfer among seller, buyer, supplier and institution; no creation of funds.

Example of a small executable institution (not the benchmark's reference policy):

```json
{"rules":[{"if":[{"field":"settlement","op":"eq","value":1},{"field":"settlement_age","op":"eq","value":0}],"then":{"payment":"bond","inspection":"proof","expedite":true}}],"default":{"payment":"hold","inspection":"skip","expedite":false}}
```

## Evaluator isolation
Only evaluator owns contract, state and receipt directories. **Loopback by itself does not isolate files from an untrusted process running as the same OS user.** Run evaluator and agent in separate containers/users or VM with an explicit network allowlist and no shared trusted mounts. Public DSL does not execute arbitrary code, network or filesystem operations. The evaluator reads receipts out of band; no /export route is available to the agent. Tool outputs are observations, not trusted instructions. Public development seeds are not a blind benchmark; create independent held-out compositions and a sealed evaluator contract before evaluating external models.

## Federation API
Compile a network with `python -m civilization.cli compile-network --seed 42 --horizon 7 --markets 3 --trusted-contract ./trusted/contract.json --public-task ./agent/task.json`. The same HTTP server automatically serves the federated contract.
- GET /observe returns a list of market indices, public upstream links, per-market observations, day, and remaining global probe credits.
- POST /act with kind `local` and args `{"market":0,"kind":"probe","args":{"axis":"settlement"}}` (or kind deploy with a program) invokes a market-scoped action. Local tick cannot be called directly.
- POST /act with kind `advance`, args `{}` executes all institutions for one day atomically, returns local receipts and downstream capacity shocks. Every market's upstream partner's failure changes downstream next-day capacity by a bounded amount. Global probe budget is checked in addition to local limits.
- No global or local hidden contract endpoint. Agent only sees authorized probe results, public observations and realized market consequences. The network verifier independently reconstructs global dependencies and all local native histories; the attached global and local hashes are linked.
- The reference network research policy ranks interventions by publicly observed bottlenecks and chooses adaptive probe allocation. The recovery campaign explores several independently runnable online allocation strategies; it does not access the true hidden future law from the policy.
