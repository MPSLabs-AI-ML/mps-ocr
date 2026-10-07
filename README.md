# pdf-data-extractor (repo)

* `core/`    -> published as **pdf-data-extractor-core** (all the code; extras choose engines, no default engine)
* `default/` -> published as **pdf-data-extractor** (empty wheel that depends on `core[pymupdf]`)

Build both: `(cd core && python -m build) && (cd default && python -m build)`
Publish both to your index; keep the pinned version in `default/pyproject.toml` in sync with core.
See `core/README.md` for usage.
