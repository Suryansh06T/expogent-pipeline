.PHONY: check test lint compile manifests clean

# Full local quality gate. CI runs the same checks.
check: lint compile test manifests

test:
	python3 note-completion-agent/scripts/selftest.py

lint:
	ruff check .

compile:
	python3 -m compileall -q note-completion-agent/scripts note-cramsheet-agent/scripts tools

# Validate and normalize every live manifest without writing changes.
# In a source-only checkout (no Output/ trees) there is nothing to validate.
manifests:
	@dirs=""; \
	if [ -d Output ]; then dirs="$$dirs Output"; fi; \
	if [ -d Vam/Output ]; then dirs="$$dirs Vam/Output"; fi; \
	if [ -n "$$dirs" ]; then \
		python3 tools/migrate_manifests.py $$dirs --json > /dev/null; \
	else \
		echo "No Output/ trees found; skipping live manifest validation."; \
	fi

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type d -name .ruff_cache -prune -exec rm -rf {} +
