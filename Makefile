# `make check` runs the budget checks and the tests that exist.
.PHONY: check

check:
	@python3 check.py
	@if [ -d tests ]; then python3 -m unittest discover -s tests -v; else echo "SKIP  tests: none exist yet (tests/ arrives with milestone 1)"; fi
