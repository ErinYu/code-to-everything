PYTHON ?= python3
.DEFAULT_GOAL := setup
PY = .venv/bin/python
RUN ?= runs/pilot
PROFILE ?= pilot
TECTONIC_FLAGS ?= --only-cached

.PHONY: setup data image check smoke plan report calibrate paper harbor harbor-check harbor-schema

.PHONY: harbor-v03 harbor-v03-check harbor-v03-controls
.PHONY: harbor-v031 harbor-v031-check harbor-v031-controls
.PHONY: harbor-v032 harbor-v032-check harbor-v032-controls preprint preprint-sources
.PHONY: harbor-v04 harbor-v04-check harbor-v04-controls v04-analysis
.PHONY: harbor-v041 harbor-v041-check harbor-v041-controls v041-analysis
.PHONY: harbor-v05 harbor-v05-check v05-analysis v05-supplement

harbor-v05:
	$(PY) -B -m benchmark.v05.package

harbor-v05-check:
	$(PY) -B -m benchmark.v05.package --check
	$(PY) -B -m benchmark.v05.check

v05-analysis:
	$(PY) -B -m benchmark.v05.report --pilots
	$(PY) -B -m benchmark.v05.report
	$(PY) -B -m benchmark.v05.diagnose
	$(PY) -B -m benchmark.v05.budget
	$(PY) -B -m benchmark.v05.followup
	$(PY) -B -m paper.v05.analysis

v05-supplement:
	$(PY) -B -m paper.v05.supplement

harbor-v041:
	$(PY) -B -m benchmark.v041.build

harbor-v041-check:
	$(PY) -B -m benchmark.v041.build --check
	$(PY) -B -m benchmark.v041.check

harbor-v041-controls:
	set -e; for control in oracle blank frozen; do \
	  $(PY) -B -m benchmark.v03.grade --routing --run runs/v041-controls --control $$control; \
	done

v041-analysis:
	$(PY) -B -m benchmark.v041.analysis

harbor-v04:
	$(PY) -B -m benchmark.v04.build
	$(PY) -B -m benchmark.v04.hardware
	$(PY) -B -m benchmark.v04.hardware --channels

harbor-v04-check:
	$(PY) -B -m benchmark.v04.build --check
	$(PY) -B -m benchmark.v04.hardware --check
	$(PY) -B -m benchmark.v04.hardware --channels --check
	$(PY) -B -m benchmark.v04.check
	$(PY) -B -m benchmark.v04.validate

harbor-v04-controls:
	set -e; for track in fusion firmware channels; do \
	  for control in oracle blank frozen; do \
	    $(PY) -B -m benchmark.v03.grade --$$track --run runs/v04-controls/$$track --control $$control; \
	  done; \
	done

v04-analysis:
	$(PY) -B -m benchmark.v04.analysis
	$(PY) -B -m benchmark.v04.analysis --thinking

preprint:
	mkdir -p output/pdf
	tectonic --untrusted $(TECTONIC_FLAGS) --outdir output/pdf paper/arxiv/main.tex
	mv output/pdf/main.pdf output/pdf/code2everything-inference.pdf

preprint-sources:
	$(PY) -B paper/arxiv/package.py

harbor-v032:
	$(PY) -B -m benchmark.v032.build

harbor-v032-check:
	$(PY) -B -m benchmark.v032.build --check
	$(PY) -B -m benchmark.v032.check

harbor-v032-controls:
	$(PY) -B -m benchmark.v03.grade --strategy --run runs/v032-controls --control oracle
	$(PY) -B -m benchmark.v03.grade --strategy --run runs/v032-controls --control blank
	$(PY) -B -m benchmark.v03.grade --strategy --run runs/v032-controls --control frozen

harbor-v031:
	$(PY) -B -m benchmark.v031.build

harbor-v031-check:
	$(PY) -B -m benchmark.v031.build --check
	$(PY) -B -m benchmark.v031.check

harbor-v031-controls:
	$(PY) -B -m benchmark.v03.grade --challenge --run runs/v031-controls --control oracle
	$(PY) -B -m benchmark.v03.grade --challenge --run runs/v031-controls --control blank
	$(PY) -B -m benchmark.v03.grade --challenge --run runs/v031-controls --control frozen

harbor-v03:
	$(PY) -B -m benchmark.v03.build

harbor-v03-check:
	$(PY) -B -m benchmark.v03.build --check
	$(PY) -B -m benchmark.v03.check

harbor-v03-controls:
	$(PY) -B -m benchmark.v03.grade --run runs/v03-controls --control oracle
	$(PY) -B -m benchmark.v03.grade --run runs/v03-controls --control blank
	$(PY) -B -m benchmark.v03.grade --run runs/v03-controls --control frozen

harbor:
	$(PYTHON) -B -m benchmark.harbor_export build

harbor-check:
	$(PYTHON) -B -m benchmark.harbor_export check
	$(PYTHON) -B -m benchmark.harbor_export.controls

harbor-schema:
	$(PYTHON) -B -m benchmark.harbor_export.schema

setup:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -r environment/requirements.txt

data:
	$(PYTHON) -m benchmark.data build
	$(PYTHON) -m benchmark.data check

image:
	docker build -t toe-worker:v0.2 environment

check:
	$(PY) -m benchmark.data check
	$(PY) -m benchmark.check

smoke:
	$(PY) -m benchmark.data check
	$(PY) -m benchmark.check --worker

plan:
	$(PY) -m benchmark.run --profile $(PROFILE) --directory "$(RUN)" --plan

report:
	$(PY) -m benchmark.report "$(RUN)"

calibrate:
	mkdir -p runs/calibration
	cd runs/calibration && ../../$(PY) ../../benchmark/pairs/paired.py
	cd runs/calibration && ../../$(PY) ../../benchmark/pairs/render_check.py
	cd runs/calibration && ../../$(PY) ../../benchmark/pairs/use_audit.py
	cd runs/calibration && ../../$(PY) ../../benchmark/outputs/check_grid.py
	cd runs/calibration && ../../$(PY) ../../benchmark/outputs/swaps.py
	cd runs/calibration && ../../$(PY) ../../benchmark/outputs/run.py
	cd runs/calibration && shasum -a 256 -c ../../benchmark/calibration.sha256

paper:
	mkdir -p output/pdf
	tectonic --untrusted $(TECTONIC_FLAGS) --outdir output/pdf paper/main.tex
	mv output/pdf/main.pdf output/pdf/code-to-everything.pdf
