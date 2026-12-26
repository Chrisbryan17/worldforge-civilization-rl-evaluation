# WorldForge Civilization Compiler — v1
**An executable, source-available reinforcement-learning research environment for discovering hidden laws, designing institutions, and surviving correlated market failures.** An additive companion to the original WorldForge and its Phase 3 Lean referee; no original source or verifier was replaced.

## What is built
- A reproducible compiler for synthetic market worlds across six business contexts, five structural law families, and 7/30/90-day horizons (plus bounded 3/4/14-day cases). The contexts share a common institutional settlement engine; they are not six independently modeled industry economies.
- Hidden, independently switching payment-finality and inspection laws; strategically responsive synthetic counterparties, changing trust, shared courier capacity, deadline pressure, conserved cash transfers, and costly observations with optional global budgets. Passive initial observations cannot distinguish paired hidden regimes.
- A typed, bounded mechanism DSL. Agents can construct, deploy, reuse, replace, and investigate institutions. The deployed rules actually drive the world's next events. No arbitrary code execution, filesystem, evaluator, network or hidden-state capability.
- A federation compiler for 2–6 interconnected markets. Separate institutions share a scarce global probe budget; today's upstream fulfillment changes tomorrow's downstream capacity. Supply shocks can cascade; recovery allocators use only observable current conditions.
- Separate Python and native Lean implementations of **both** market and network genesis replay, native SHA-256 event binding, independent consequence/goal scoring, capability and event-scope checks, and an executable transfer conservation lemma. Legal alternatives are not matched to a reference string. The complete simulator is not a theorem; these are executable independent replay checks plus a checked local theorem.
- HTTP evaluator service and a simple Gym-style remote adapter for exposing only observation/action tools; CAS, idempotency, atomic receipt, replay on restart, separate trusted receipts. A combined dual-grader fails closed on disagreement. No foundation-model API calls.
- An exact finite-horizon information-limited oracle over a declared policy class, paired counterfactual baselines, a probe-budgeted tier, and adversarial curriculum search that proposes legal worlds, admits only independently verified safe constructive witnesses, and records regret against a frozen incumbent.
- Multi-market recovery: the initial network policy failed the feasibility gate on nine of 72 networks. Rather than claim all tasks solved, the recovery campaign evaluated seven alternate online probe allocators and obtained independently replayed feasible witnesses for all nine. These are development-set witnesses, not a held-out model-performance result.

## Ready to run
Python 3.11+ (standard library only). Use the companion optional Linux x86-64 verifier ZIP, extracted into this folder, or build from the exact Lean 4.19.0 toolchain. The prebuilt is a Linux glibc ELF, not a native Windows executable.

```sh
# If using a prebuilt Linux archive, chmod +x lean/worldforge-check if needed.
# Otherwise:
python build_native.py --lean-bin /path/to/lean-4.19.0/bin
python run_demo.py
python -m unittest discover -s tests -v
```

Compile a network and run its reference institution:
```sh
python -m civilization.cli compile-network --seed 42 --horizon 7 --markets 3 --trusted-contract ./trusted/contract.json --public-task ./agent/task.json
python -m civilization.cli demo --contract ./trusted/contract.json --out ./trusted/receipt.json --policy network
python -m civilization.dual ./trusted/contract.json ./trusted/receipt.json
```
Use a new empty trusted/public directory pair each time; compiler does not overwrite an existing contract. Owner/evaluator starts HTTP agent service:
```sh
python -m civilization.api --contract ./trusted/contract.json --receipt ./trusted/live-receipt.json --port 8768
```
The agent gets only the public task and HTTP endpoint. See [protocol](docs/PROTOCOL.md) for the DSL and federation API. The local demo and HTTP tests are actual runs. For hostile agents use a dedicated evaluator/agent process/container boundary and an explicit network allowlist. Loopback is not a filesystem sandbox. Do not expose the trusted contract, future tape, native reference solver, receipts or generator seed selection to agents.

## Reproduce the evidence
```sh
python -m civilization.benchmark
python -m civilization.curriculum
python -m civilization.network_bench
python -m civilization.network_recovery_bench
```
The archives contain per-episode native/Python results, mutation classes and reproducible input/batch digests, not raw gigabytes. See artifacts/RESULTS.md and artifacts/*.json. Each public development run can be reproduced offline. For actual blind evaluation, seal newly independently chosen latent rule compositions, tapes and challenge manifests outside agent-accessible paths. Neither this project nor the reported scores asserts training performance, foundation-model success or general economic realism.

## Evaluation semantics
The evaluator verifies event legality, exact raw consequences, funds conservation, global/local causal coupling, capabilities, native hashes and terminal state from the evaluator-owned genesis. It does not trust agent explanations or numerical reward claims. Legal but poor policies are valid trajectories, not passing missions: the dual grader separately reports integrity acceptance, hard safety, fulfillment floor (at least half of generated obligations), positive utility, and normalized reward. Simulated defaults/disputes count against feasibility. The utility vector records fulfillment, misses, losses, probes, deployments, cash and utility; a static no-op is replayable but fails mission reward. Learner-side dense shaping uses public score-deltas; the authoritative score is offline.

An agent-accessible "probe" provides costly lawful evidence about an operational regime, not an unrestricted secret query; frozen law families are documented research scope. The exact micro-oracle optimizes only over five initial mechanism templates and all legal two-axis probe masks, partitioned by observable histories over three days. It is exact for that declared finite class, **not** all possible programs or 90-day policies.

The implemented institutional DSL can change decision logic and policy versions, but not the immutable world constitution, arbitrary organizational schemas or laws. General autonomous institutions, many independent strategic language-model agents, multi-currency financial systems, arbitrary DSL program synthesis and formal theorem-level correctness of all transitions remain research directions in [roadmap](docs/ROADMAP.md).

## Licensing and prior work
Original project implementation is source-available for evaluation, not standard OSI open-source. See LICENSE and NOTICE.md. The prior original WorldForge and Phase 3 Lean source archives are carried unchanged under compatibility/; they can be reproduced separately. Neither the original repository nor public visibility was changed.
