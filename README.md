# pdf-data-extractor

* `core/`    -> **pdf-data-extractor-core**: all the code; extras choose engines. Dev project (uv, Python 3.13).
* `default/` -> **pdf-data-extractor**: empty wheel that depends on `core[all]` (bare install = every engine).

```bash
cd core && uv sync && uv run pytest
(cd core && uv build) && (cd default && uv build)     # publish both; keep the pin in default/ in sync
```
See `core/README.md`.
