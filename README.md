# WorldForge Civilization — native RL and Lean evaluation

Discover hidden rules and allocate scarce observations in interconnected fictional markets. The native residual controller picks among eight daily adjustments to a fixed public-information greedy institution; independent Python and Lean implementations replay its exact lawful consequences. This is an additive companion to [WorldForge](https://github.com/Chrisbryan17/worldforge), not a replacement of the baseline repository.

## Verified historical experiment, December 25, 2026
Two frozen PufferLib 5 FP32 controllers each beat the development-selected greedy policy on a 96-world bank and a disjoint 128-world replication. Replication: **+5.90% and +5.50%** synthetic utility per market-day; paired 95% intervals for absolute differences [1.353, 2.980] and [1.350, 2.647]. Both achieve zero transaction losses and improve feasible counts from 114/128 to 119/128 and 117/128. All 544 learned-policy traces across development and the two test banks were independently replayed by Python and Lean. Safety is enforced by the institution, not learned independently. These are synthetic scores, not commercial performance or external SOTA. No sealed test-bank seeds, traces or learned weights are included; the historical numerical result is an aggregate report of the retained private experiment, not claimed to be reproduced from this release alone.

## Run the release's independent demonstration
Requirements: Python 3.11+, GCC, Lean 4.19.0 `lean` and `leanc` installed. From this repository:

```sh
python reference/build_native.py --lean-bin /path/to/lean/bin
python reference/run_demo.py
PYTHONPATH=reference python -m unittest discover -s reference/tests -v
python -m unittest discover -s tests -p 'test_residual.py' -v
```

The last test checks action-zero equality to the scripted allocator, explicit random residual alternatives, exact native/Python state and reward agreement, and independent Lean checks on newly generated demonstration cases. The `native/worldforge_residual.h` adapter and `.ini` are original source for the historical PufferLib integration (external upstream commit `64e45702080a4fd60873ba0fbd0de6f08a16520b`); this release intentionally omits private notebook and training-bank assets and does not assert a complete standalone GPU trainer. The release tests exercise independent native C + Python + Lean without GPU. `scripts/cases.py` contains only the exact public-layout packing helper; the original sealed-bank generator is excluded. Historical `reference/README.md` is retained for provenance; compatibility archives and its historical result artifacts are intentionally not distributed.

Source-available for evaluation only, not OSI open source. See [LICENSE](LICENSE), [NOTICE](NOTICE.md) and preserved independent third-party notices.
