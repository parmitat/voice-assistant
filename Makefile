# SentinelTrace — task runner. `make run` is the one-command evaluation routine.
PY ?= python3
VENV ?= .venv
BIN := $(VENV)/bin

.PHONY: run docker install test test-unit test-invariants test-adversarial test-eval benchmark benchmark-full api dashboard lint clean

run: install                       ## one command: install pinned deps + full sample evaluation (< 3 min)
	$(BIN)/python src/backend/scripts/run_demo.py

docker:                            ## same evaluation inside the production container
	docker build -t sentinel-trace . && docker run --rm sentinel-trace

install: $(BIN)/activate
$(BIN)/activate: requirements.txt
	$(PY) -m venv $(VENV)
	$(BIN)/pip install --no-deps -r requirements.txt
	$(BIN)/pip check
	touch $(BIN)/activate

test: install                      ## all automated suites (unit, integration, invariants, adversarial, evaluation, performance)
	$(BIN)/python -m pytest -q

test-unit: install
	$(BIN)/python -m pytest -q tests/unit
test-invariants: install
	$(BIN)/python -m pytest -q tests/invariants
test-adversarial: install
	$(BIN)/python -m pytest -q tests/adversarial
test-eval: install
	$(BIN)/python -m pytest -q tests/evaluation

benchmark: install                 ## 10,000 calls · sequential vs threads vs processes
	$(BIN)/python src/backend/scripts/run_benchmark.py --n 10000 --batch-sizes 1000

benchmark-full: install            ## 100,000 calls (several minutes) -> src/backend/benchmark_reports/
	$(BIN)/python src/backend/scripts/run_benchmark.py --n 100000 --batch-sizes 1000 5000 --concurrency 16

api: install                       ## API on :8001 (in-memory DB unless MONGO_URL is set)
	cd src/backend && ../../$(BIN)/uvicorn server:app --host 0.0.0.0 --port 8001

dashboard:                         ## React dashboard on :3000 (needs Node 20+, yarn; run `make api` first)
	cd src/frontend && yarn install --frozen-lockfile && yarn dev

lint: install
	$(BIN)/python -m flake8 src/backend --max-line-length 140 \
	  --per-file-ignores="src/backend/scripts/*.py:E402,src/backend/engine/policies.py:E501,src/backend/adversarial/scenarios.py:E501,src/backend/evaluation/holdout.py:E501"

clean:
	rm -rf $(VENV) .pytest_cache
