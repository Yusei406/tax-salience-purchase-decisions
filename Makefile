.PHONY: reproduce download test
PYTHON ?= python3
reproduce:
	PYTHONPATH=src OPENBLAS_NUM_THREADS=1 $(PYTHON) -m tax_salience.pipeline all
download:
	PYTHONPATH=src $(PYTHON) -m tax_salience.pipeline download
test:
	$(PYTHON) -m pytest -q
