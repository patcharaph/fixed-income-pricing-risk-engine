# CLAUDE.md

Python library for fixed income pricing and risk. Managed with `uv`.

- Source: `src/fixed_income/` (src layout, package `fixed_income`)
- Tests: `tests/` — run with `uv run pytest`
- Add deps: `uv add <pkg>` (dev: `uv add --dev <pkg>`)
- Python >=3.10 (local interpreter is 3.10)
- pytest is pinned `<9.2`: 9.2.0 fails at startup with an INTERNALERROR (`NodeId` has no `_str_cache`)
