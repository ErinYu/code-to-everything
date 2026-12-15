PYTHON ?= python3
.DEFAULT_GOAL := setup
PY = .venv/bin/python
RUN ?= runs/pilot
PROFILE ?= pilot
TECTONIC_FLAGS ?= --only-cached

.PHONY: setup data image check smoke plan report calibrate paper harbor harbor-check harbor-schema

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
