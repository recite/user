.PHONY: build check check-python check-js lint serve ci-docker browser

build:
	python3 -m scripts.generate_dashboard_data

check: check-python check-js

check-python:
	python3 -m unittest discover -s tests -v
	python3 -m scripts.generate_dashboard_data --check
	python3 -m scripts.verify_counts

check-js:
	node --check docs/app.js
	node --test tests/*.mjs

lint:
	black --check scripts/*.py tests/*.py
	isort --profile black --check-only scripts tests
	flake8 --max-line-length 88 --extend-ignore E203 scripts tests

ci-docker: check-js
	docker run --rm -v "$(CURDIR):/work:ro" -w /work -e PYTHONDONTWRITEBYTECODE=1 python:3.14-bookworm sh -ec 'pip install -q --no-cache-dir black isort flake8 && make lint check-python'

serve:
	python3 -m http.server --bind 127.0.0.1 --directory docs 8000

browser:
	python3 tests/browser.py
