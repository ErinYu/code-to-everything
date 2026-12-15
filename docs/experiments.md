# TOE experiments

Use Python 3.11+ from the repository root. The analyzer uses only the
standard library and the local task definitions. It reads observations
without executing submissions or calling models. It writes one JSON
document to stdout. Invalid input exits with status 2 on stderr.

```sh
python3 -B -m benchmark.experiments runs/pilot/model.jsonl
cat runs/pilot/deepseek-flash.jsonl runs/pilot/deepseek-v4-pro.jsonl | \
  python3 -B -m benchmark.experiments - --metadata runs/design.json
python3 -B -m benchmark.experiments runs/matched.jsonl --metadata runs/design.json
```

Supply only observation files. Avoid `runs/pilot/*.jsonl` because it also
matches incompatible `*.grid.jsonl` files. Concatenate complete JSONL files for a
multi-model or multi-seed panel. Do not repeat a run. All [v0.2 inputs](data.md)
are **public development**. The analyzer keeps these rows under
`public_dev[budget]`, separate from any future H3 holdout.

## Observation contract

Use one UTF-8 JSON object per line. Additional runner fields are allowed.
Duplicate keys, blank lines, missing required fields, duplicate observations
and inconsistent frozen sources fail the entire input.

| Required field | Value |
| --- | --- |
| `model` | Exact checkpoint identifier, a nonempty string |
| `seed` | Nonnegative integer sampling index, also the quartet seed |
| `budget` | Nonempty code identifying the entire inference protocol, including tools, decoding, tokens, retries, time limits and grader version |
| `suite` | `outputs` or `pairs` |
| `task`, `family`, `track` | Output ID such as `image.bounce`, family `bounce`, track `image`. For pairs use `<mode>:<opaque_id>`, the case family and track `pairs` |
| `mode`, `variant` | Outputs use `frozen` with `base`, `A`, `B`, `AB`. Pairs use `base`, `placebo`, `diagnostic` or `stated` with `member` |
| `source_sha256` | Nonempty string identifying the submitted source. The analyzer checks equality and has no access to the source bytes |
| `passed`, `score` | JSON boolean and finite number in [0, 1]. Higher is better |
| Pairs only | Integer `a`, `b`, `rule` and integer flags `valid`, `preview`, `A`, `B`, `AB`, `keep`, `use`. Rule and flags are 0 or 1. Pass requires every flag |

Each output unit is one model, budget, task and seed. Submit the four
variants of `quartet(task, seed)` using one source digest. For public tasks
the analyzer checks `params` against that function when present. Tracks are
`image`, `video`, `audio`, `joint`, `voxel` and `control`.

Each pair unit is one model, budget, mode, family, a, b and seed. Submit
both rules, including two rows for a shared prompt. Base and placebo each
require the same ID and source across rules within that mode. Their common
checks must agree and the rules cannot both succeed on A, AB or use.
Diagnostic and stated prompts can differ by rule.

## Coverage and missing data

- A recorded failure counts. A missing variant or rule excludes the entire
  unit. `incomplete` lists missing members with keys `[task, seed]` or
  `[family, a, b, seed]`. Wholly absent public units cannot be inferred.
- Compare models only within a budget. Use the intersection of complete
  (task, seed) cells across the relevant models. Even a model with only
  partial quartets can make that intersection empty. Inspect `panel.models`,
  `common_seeds`, `excluded_complete` and `missing_tracks` before interpreting
  a comparison. Coverage can differ between H1 and H2.
- Average seeds within each task, tasks within each track, then observed
  tracks equally for `macro`. A partial macro describes only its observed
  tracks. Missing tasks can bias results even after matching.
- Undefined outcomes are JSON `null`. An empty reversal list means the
  comparison was possible and no strict reversal was found.

## H1 · Independent coding ability

The optional metadata file is a JSON object with only `coding` and/or
`h3`. Omit either section when its evidence is unavailable. This template
uses placeholders. Replace the quoted score placeholder with a JSON number.

```json
{
  "coding": {
    "benchmark": "<independent benchmark, version and scoring protocol>",
    "independent": true,
    "scores": {"<exact model ID>": "<finite numeric score>"}
  }
}
```

Use one external higher-is-better scale, recorded independently of TOE.
Only output models with supplied scores enter the H1 panel. The report
lists unmatched IDs. No score is inferred from submissions.
`h1.spearman` reports correlations across models for each observed track
and the balanced macro. Endpoints are base, mean edited, AB and all-four
pass rates, plus base and mean edited scores. Ranks use midranks for ties,
rounding TOE means to 12 decimal places first. Fewer than three models,
constant ranks or no common data leave the corresponding correlation blank.
These are descriptive associations. Related models can share training data.

## H2 · Frozen-program fidelity and reuse

`h2.per_model` uses each model's own complete quartets and shows task,
track and macro summaries. Use `h2.matched` for rankings. For both pass
rates and scores, `edited` averages A, B and AB equally and `change` is
edited minus base. `all_edits` requires every edit to pass. `all_four`
also requires base. `lost` and `gained` are unconditional rates of passing
only the base side or only the all-edits side of that comparison.
`retained_given_base` divides the weighted all-four rate by the weighted
base rate where positive.

`reversals` lists model pairs whose base ordering reverses on mean edits,
AB or all-edits pass rate, or on mean edits or AB score for a base-score
ordering. Both margins must exceed 1e-12. Inspect margins and panel size
before interpreting a reversal.

Optional `pair_evidence[model]` averages the two members per complete pair,
then gives each pair-seed equal weight. `both` requires both rules to pass.
Each contrast subtracts the indicated earlier mode on exactly the same
family, a, b and seed intersection. Diagnostic minus placebo tests informative
evidence against an additional uninformative observation. Other contrasts
compare diagnostic, placebo and stated with base. Check `keep` for preservation
and `use` for deployment. Separate mode means can have different coverage.

## H3 · Matched execution-feedback training

H3 is blank by default. One optional design per invocation specifies two
checkpoint arms and an independently sealed output panel. Replace the
placeholders below with documented identifiers. The seeds are sampling
indices. No benchmark measurements belong in this file.

```json
{
  "h3": {
    "budget": "<exact inference protocol code>",
    "seeds": [0, 1],
    "tasks": ["image.<new_family>", "video.<new_family>"],
    "provenance": "<sealed split manifest ID and exclusion audit reference>",
    "sealed": true,
    "base": {
      "model": "<control checkpoint ID>",
      "vendor": "<vendor>",
      "parent": "<common parent checkpoint hash>",
      "training_protocol": "<matched training recipe ID>",
      "training_families": ["<training_family>"]
    },
    "execution_feedback": {
      "model": "<treated checkpoint ID>",
      "vendor": "<vendor>",
      "parent": "<common parent checkpoint hash>",
      "training_protocol": "<matched training recipe ID>",
      "training_families": ["<training_family>"]
    }
  }
}
```

- Use distinct checkpoints from one vendor and parent. Match architecture,
  training seed, data, optimizer, compute and schedule in the recipe ID.
  The arms differ only in execution feedback. Both training-family lists
  must describe the same nonempty set. Include families used for tuning
  and selection. Unrelated API models cannot supply this contrast.
- Family IDs match `[a-z][a-z0-9_-]*`. Reserve whole mechanisms across
  tracks and suites. Any public output or pair family, or overlap with
  training, invalidates the holdout. New parameters, renamed mechanisms
  and fresh seeds do not establish novelty. The analyst must audit the
  provenance, score independence and protocol claims externally.
- Supply exactly the declared held-out tasks × seeds × arms under one
  budget. Extra held-out models, budgets or seeds and contradictory
  metadata are errors. Missing quartets appear in `missing_or_incomplete`
  and leave `effect` blank. Public rows never fill a gap.
- Average task-seed cells within a family, then weight families equally.
  `delta` is feedback minus base. `delta.change_passed` contrasts the
  edited-minus-base gaps. The two-sided exact sign test counts family
  wins and losses on mean edited pass rate, excluding ties within 1e-12.
  It assumes independent, equally likely directions under the null and
  is undefined without non-ties. A single checkpoint pair cannot measure
  variation across training runs.
