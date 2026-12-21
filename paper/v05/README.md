# How Many Python Actions Does It Take to Reconstruct an Audiovisual Rack?

[Five-page supplement](../../output/pdf/code2everything-v05.pdf) · [Task and scoring protocol](../../docs/harbor-v05.md) · [Original manuscript](../arxiv/README.md)

Ailing Yu · Research draft · December 2026

GPT-6.3 Astra passed 11 of 24 installations with up to two Python actions and 20 of 24 with up to six. The longer sessions kept all 11 passes. For eight of the nine gains, the two-action session ended without a submission. Both sessions started from scratch, so the paired comparison cannot tell us how a continuation of any particular two-action run would have behaved.

## What the tables count

- [Original episodes](../../data/v0.5/outcomes.csv) cover four two-action configurations and one GPT-6.3 six-action control, 24 devices each. Pairing uses setting and within-setting device index. The scorer requires all 27 checks on a device. The 27 checks share one program.
- [Later episodes](../../data/v0.5/followup.csv) cover two additional models on those same devices. The [follow-up commitment](../../data/v0.5/followup.json) links to the hash of the [original commitment](../../data/v0.5/holdout.json). These data add 48 episodes and zero new installations.
- [Later action counts](../../data/v0.5/followup-actions.csv) flag replies consisting only of an empty dictionary and allow token totals to be checked against each episode. We added this diagnostic after observing the first replies. It never changes a score.
- [Action diagnostics](../../data/v0.5/actions.csv) count individual turns. The [larger-budget probe](../../data/v0.5/budget.csv) uses selected truncated prompts. Neither diagnostic replaces any episode. The [40 development pilots](../../data/v0.5/pilots.csv) informed the evaluation design and stay out of every held-out denominator.

## Rebuild offline

After setup, the analysis reads public records only. No model credentials, private installations or Docker runtime are needed. The JSON includes matched outcomes, within-device token changes, a leave-one-setting-out sensitivity analysis and counts of distinct devices with truncated actions.

```sh
make setup
make v05-analysis
.venv/bin/python -B -m paper.v05.analysis
.venv/bin/python -B -m unittest benchmark.v05.test_followup
.venv/bin/python -m pip install reportlab==4.4.10
make v05-supplement
```

The supplement documents two unresolved watchdog interruptions in the original panel and one in the later comparison. The analysis reports rates with interruptions excluded, counted as failures or credited as passes. All devices are now seen. Future tuning or confirmatory comparisons require a fresh panel. The original manuscript and its source archive are unchanged. This draft has no arXiv identifier. AI tools assisted with implementation, experiments and writing.
