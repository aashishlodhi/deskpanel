.PHONY: test lint demo check
test:
	python3 -m unittest discover -s tests -v
lint:
	python3 -m ruff check deskpanel tests
check: lint test
	python3 -m compileall -q deskpanel tests
	for f in deskpanel/web/*.js; do node --check $$f; done
demo:
	python3 -m deskpanel --demo
