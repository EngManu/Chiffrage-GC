# BatiChif — raccourcis de développement
PYTHON ?= python3

.PHONY: all build skills test audit verifier verifier-ui clean aide

aide:
	@echo "make build     assemble dist/BatiChif.html depuis src/"
	@echo "make skills    génère skills/<id>/SKILL.md depuis src/data/competences/"
	@echo "make test      lance les 24 tests du moteur"
	@echo "make audit     audite examples/projet-demo.json"
	@echo "make verifier  build + skills + validate + tests (ce que fait la CI)"
	@echo "make verifier-ui  parcours navigateur : plan & métré, PDF, liaison et chiffrage par défaut"
	@echo "make all       tout régénérer"

all: build skills
	@echo "OK — dist/BatiChif.html et skills/ à jour"

build:
	$(PYTHON) build.py --check

skills:
	$(PYTHON) scripts/generer_skills.py

test:
	$(PYTHON) -m pytest tests -q

audit:
	$(PYTHON) scripts/batchif.py audit examples/projet-demo.json

verifier: build skills
	$(PYTHON) scripts/validate_skills.py
	$(PYTHON) scripts/generer_skills.py --verifier
	$(PYTHON) -m pytest tests -q

verifier-ui: build
	$(PYTHON) tests/test_plan_metre_ui.py
	$(PYTHON) tests/test_plan_metre_pdf.py
	$(PYTHON) tests/test_liaison.py

clean:
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache
