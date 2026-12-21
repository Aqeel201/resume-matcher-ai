PYTHON ?= python3
export PYTHONPATH := src

.PHONY: install data test check clean

install:
	$(PYTHON) -m pip install -r requirements.txt

# Regenerate data/synthetic/*.csv (byte-identical for seed 42)
data:
	$(PYTHON) -m matcher.data_gen --out data/synthetic --seed 42

test:
	$(PYTHON) -m pytest -q

# Regenerate and fail if the committed CSVs changed
check: data
	git diff --exit-code -- data/synthetic

clean:
	rm -rf .pytest_cache src/*.egg-info
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
