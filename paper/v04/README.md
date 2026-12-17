# Sensor fusion and controller synthesis across four model configurations

[Read the empirical supplement](../../output/pdf/code2everything-v04.pdf) · [Experimental protocol](../../docs/harbor-v04.md) · [Original manuscript](../arxiv/README.md)

This supplement expands the v0.3.2 study with new planning and controller synthesis tasks. The original manuscript and source archive remain unchanged. The follow-up reports three separately collected task panels and an exploratory DeepSeek thinking control.

The tables are generated from [first responses](../../data/v0.4/outcomes.csv) and [additional reasoning runs](../../data/v0.4/thinking.csv). The [diagnostic counts](../../data/v0.4/diagnostics.csv) refer to 63 failed planning programs. See the [full protocol](../../docs/harbor-v04.md) for the definitions of errors, matched devices and overlapping counts.

Run these commands at the repository root in a clean Python environment to regenerate the tables and PDF.

```sh
make setup
.venv/bin/python -m pip install reportlab==4.4.10
make v04-analysis
.venv/bin/python -B -m paper.v04.supplement
```

The last two pages use the [routing challenge](../../docs/harbor-v041.md) and its [first responses and literal-only replays](../../data/v0.4.1/outcomes.csv). Run `make v041-analysis` to inspect those counts independently.

The publication is a research draft by Ailing Yu. No arXiv identifier has been assigned. AI tools assisted with the implementation, experiments and manuscript.
