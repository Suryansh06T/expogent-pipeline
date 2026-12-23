# Contributing

This is a personal study repository, but the pipeline is structured so changes
can be reviewed and tested like a small software project. Contributions should
keep the deterministic tooling healthy and avoid increasing per-run model cost
without a measured quality benefit.

## Before you start

1. Read [README.md](README.md) and the relevant page under [docs/](docs/README.md).
2. Run the quality gate:

   ```bash
   python3 -m pip install -r requirements-dev.txt
   make check
   ```

3. Never commit a `.env` file, API key, downloaded credential, generated build
   debris, or private course content. This public repository tracks pipeline
   code, docs, tools, and fixtures only; see
   [docs/repository-layout.md](docs/repository-layout.md).

## Workflow

- Create a topic branch from `main`.
- Keep commits focused and use the imperative mood
  (`Fix figure routing for explicit templates`).
- Update documentation when behavior, CLI flags, paths, or output contracts
  change.
- Re-run `make check` before opening a pull request.
- Describe the verification you performed, including any manual PDF inspection.

## Changing prompts or agents

Prompts are part of the pipeline's contract. When editing them:

- Preserve the hard-error/warning split: only hard errors should trigger a
  repair.
- Keep repairs surgical: edit only the named block, item, or figure.
- Do not add a model call when a deterministic script can answer the question.
- Re-check the context-discipline rules in
  [docs/architecture.md](docs/architecture.md).

## Changing figures

The figure system is deliberately cheap-first. If you add a template or change
the router:

- Add or update regression coverage in
  `note-completion-agent/scripts/selftest.py`.
- Verify that a wrong figure cannot be selected for a different request.
- Keep the fuzzy-library threshold conservative.
- See [docs/figures.md](docs/figures.md).

## Secrets

API keys belong in the subproject `.env` file, which is ignored. Configuration
files should reference `{env:DEEPSEEK_API_KEY}`, never a literal key. If a key
is accidentally committed, rotate it immediately and see [SECURITY.md](SECURITY.md).

## Pull request checklist

- [ ] `make check` passes.
- [ ] New or changed behavior is documented.
- [ ] Tests cover the change (or the reason they cannot is explained).
- [ ] No secrets, `.env` files, build debris, or unrelated large binaries.
- [ ] Commit messages are clear and scoped.
