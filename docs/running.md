# Running TOE v0.2

The benchmark modules in `benchmark/outputs` and `benchmark/pairs` come from
`TOE-Research-Pack-v0.2.zip` (SHA-256
`164b4e42bfb7cbc4262a2e31606735dedffaa662613b34f33a70d14c47d91a04`).
The Python source files and original requirements in those directories
match the archive's checksum list. The new runner, versioned development
data and analysis modules live separately. The original package's
calibration measurements are excluded from model observations.

## Setup and controls

Run the Makefile from the repository root. Use `make setup PYTHON=python3.11`
to select a host Python. The worker runs Python 3.11 in a pinned Linux image.
The worker and host grader share NumPy and Pillow pins. Set up Docker first
and rebuild with `make image` when the worker changes. The host uses POSIX
pipes. To run the full positive control outside the model panel:

```sh
.venv/bin/python -m benchmark.grid runs/control --reference --workers 2
```

This grades one standalone reference program across 716 configurations.
For the original offline calibration suite, run `make calibrate` with
`shasum` installed. It regenerates controls in `runs/calibration/` and
compares 15 files to the original archive's SHA-256 digests. This includes
29,806 directed substitutions and 917 timing trials, and can take several
minutes. Inspect numerical or serialization differences before interpreting
a digest mismatch. Run this separately from the model pilot.
The original calibration scripts use their own working directory for CSV
outputs. Run them in scratch space, never alongside model reports. For
example, from the repository root:

```sh
repo=$PWD
scratch=$(mktemp -d)
(
  cd "$scratch" || exit 1
  "$repo/.venv/bin/python" "$repo/benchmark/outputs/check_grid.py"
  "$repo/.venv/bin/python" "$repo/benchmark/pairs/render_check.py"
  "$repo/.venv/bin/python" "$repo/benchmark/pairs/use_audit.py"
)
```

## Generation profiles

Each run uses one sampling index and a new context for each distinct
prompt. Its user message is exactly the public prompt. IDs and ground truth stay
local. The two built-in choices are `deepseek-flash` and `deepseek-v4-pro`.
The [DeepSeek chat API](https://api-docs.deepseek.com/api/create-chat-completion/)
runs with thinking disabled and temperature zero. Output budgets are
4,096 tokens per Python program and, by default, 1,024 per expression pair.
The rule suite adds a fixed system instruction requesting one JSON array
on one line, plain ASCII quotes and no prose. The instruction supplies no
example or rule hints. It is stored verbatim in the request cache and its
digest distinguishes inference budgets. The seed picks
a repeatable parameter quartet and distinguishes sample caches. It is not
sent as a provider RNG seed. API aliases can change over time.

| Profile | Output prompts | Pairs | Rule prompts | Calls per model | Quartet trials | Member checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| smoke | 6 | 3 | 18 | 24 | 24 | 24 |
| pilot | 18 | 6 | 36 | 54 | 72 | 48 |
| full | 18 | 36 | 216 | 234 | 72 | 288 |

Smoke uses the first template per track and first pair per rule family.
Pilot uses the first and last pair in each family's declared ordering.
Full includes every public prompt. Every profile executes one quartet per
selected task. The separate `benchmark.grid` sweep covers all 716 configurations
and requires all 18 cached programs. Its 72 overlapping trials are checked
for consistency by the reporter. It never issues paid requests.

```sh
.venv/bin/python -m benchmark.run --profile full --suite pairs --rule-tokens 1024 --rule-format array --workers 4 --directory runs/pairs-full --plan
```

Replace `--plan` with `--live` to allow paid generation. Set
`DEEPSEEK_API_KEY` through the environment. The runner sends the key only to
the official DeepSeek endpoint. Credentials are never included in the cache
or passed into Docker. Check the provider's [pricing](https://api-docs.deepseek.com/quick_start/pricing/)
before a large run. The ledger records usage rather than estimates of billed cost.

For the two models, this rule-only panel uses 432 completions and grades
576 members. The original pilot used `--rule-tokens 256 --rule-format original`.
Use `--rule-tokens 1024 --rule-format original` to vary the cap alone.
Use a separate run directory for each condition. Old manifests without
these options replay with their original settings. Python prompts never
receive the array instruction. The format change is an intervention on
generation, so compare models within each protocol.

Keep one directory per profile, suite, seed, model list and worker image.
Rerun a command to reuse the recorded responses after interruption. Without
`--live`, any missing response stops the run. Only successful API responses
are cached. `--workers` caps concurrent requests per model. Transient transport
errors, rate limits and selected server failures allow up to three attempts.
Plan counts are unique completions before retries. Completed replies receive
no retries for format or correctness. Persistent provider failures interrupt
the panel, while blank, truncated
and incorrect submissions remain in the denominator. The parser trims
whitespace and unwraps one whole Markdown fence. It never repairs malformed
JSON, infers an answer from prose or changes program logic.

Use `make report RUN=runs/pairs-full` to audit a finished run. Model observations
are stored as `<model>.jsonl`, with per-request metadata in
`<model>.usage.json`, private responses under `responses/`, and the run
settings in `run.json`. The reporter matches response IDs, source digests,
usage rows, expected counts and, when present, repeated grid trials.
`*.partial` files are intermediate streams. Analyze only the completed panel.

## Score submissions from other models

Save one JSON object with four fields. Supply the exact checkpoint `model`,
inference protocol `budget`, integer `seed`, and a `responses` object mapping
each prompt ID to raw text. A rule answer is a string containing the JSON
array. Use the same budget label only for genuinely matched conditions.
The following exports the ordered pilot requests for local adapters.

```sh
mkdir -p runs/external
.venv/bin/python - <<'PY' > runs/external/requests.jsonl
import json
from benchmark.run import cases, jobs

for mode, item in jobs("pilot", "both", cases("pilot")):
    print(json.dumps(item))
PY
```

Use the ID only for joining. Send each `prompt` in a fresh context. Save
the completed object in `runs/external/submission.json`, then run:

```sh
.venv/bin/python -m benchmark.score runs/external/submission.json --profile pilot > runs/external/observations.jsonl
.venv/bin/python -m benchmark.experiments runs/external/observations.jsonl
```

`--suite outputs` and `--suite pairs` allow separate submissions. A missing
ID is a data collection error. An explicit empty response is a failure.
For H1 or H3, supply the independent metadata and observation files described
in [the analysis guide](experiments.md). The runner evaluates checkpoints.
Training new checkpoints and acquiring sealed families are separate studies.

## Execution boundary

Treat model responses as untrusted. The Python worker runs in a fresh
non-root Docker container per configuration, with no host mounts, no
network, a read-only root filesystem, a 20 MiB scratch filesystem, one CPU,
512 MiB of memory, a process limit and a 12-second host deadline. It transfers
at most 16 MiB of output artifacts. The host accepts a fixed set of names,
grades files in a temporary directory and owns the interactive simulator.
The rule suite uses the original bounded expression interpreter. Never run
generated source directly on the host. Use an isolated evaluation machine
for adversarial submissions. Docker and parsers are part of the trust boundary.

The public input split supports development. The current runner evaluates
frozen source. Revision, regeneration and feedback training require their
own explicitly budgeted protocols.
