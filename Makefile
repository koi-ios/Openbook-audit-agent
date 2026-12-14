# `make check` runs the budget checks and the tests that exist.
.PHONY: check m1

check:
	@python3 check.py
	@if [ -d tests ]; then python3 -m unittest discover -s tests -v; else echo "SKIP  tests: none exist yet (tests/ arrives with milestone 1)"; fi

m1:
	python3 bench/score.py worlds/seed-1 m1-1 m1-2 m1-3
