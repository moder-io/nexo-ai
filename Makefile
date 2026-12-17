PYTHON ?= python3

.PHONY: check
check:
	env -u NEXO_TEST_DB $(PYTHON) -m pytest -q
	npm --prefix web run build
