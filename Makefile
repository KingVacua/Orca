# Local gates. The pre-push audit runs `make test` when it finds no npm or
# pytest setup, so this target is what gates a push. It runs the same three
# checks as CI, in the same order: tests, registry validation, demo.
#
# PYTHON picks .venv/bin/python when that venv exists, otherwise python3.
# Set it yourself to override: make test PYTHON=python3.12

VENV_PYTHON := .venv/bin/python
PYTHON ?= $(if $(wildcard $(VENV_PYTHON)),$(VENV_PYTHON),python3)
PYTHONPATH_SRC := src

.PHONY: test tests setup preflight validate demo

# One-time local setup: the tests and the CLI need PyYAML.
setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -e .

test: preflight
	PYTHONPATH=$(PYTHONPATH_SRC) $(PYTHON) -m unittest discover -s tests -v
	PYTHONPATH=$(PYTHONPATH_SRC) $(PYTHON) -m orca_registry validate registry/engines.yaml
	$(PYTHON) examples/demo.py

tests: test

# Fail early with a fix, instead of 4 confusing test errors from the missing
# YAML parser.
preflight:
	@$(PYTHON) -c "import yaml" 2>/dev/null || { \
		echo "PyYAML is missing for $(PYTHON)."; \
		echo "Fix: make setup   (creates .venv and installs PyYAML)"; \
		exit 1; }

validate:
	PYTHONPATH=$(PYTHONPATH_SRC) $(PYTHON) -m orca_registry validate registry/engines.yaml

demo:
	$(PYTHON) examples/demo.py
