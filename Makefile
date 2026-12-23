CFLAGS = -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror
PY = $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
.PHONY: build test clean demo benchmark report probe
build: bin/controller bin/workload
bin/%: src/%.c
	mkdir -p bin
	$(CC) $(CFLAGS) $< -o $@
test: build
	$(PY) tests/suite.py
probe: test
	$(PY) scripts/run_experiments.py probe
demo: test
	$(PY) scripts/run_experiments.py demo
benchmark: test
	$(PY) scripts/run_experiments.py benchmark
report:
	$(PY) scripts/analyze_results.py $(RUN)
	$(PY) scripts/plot_results.py $(RUN)
	$(PY) scripts/diagrams.py
clean:
	rm -f bin/workload bin/controller


