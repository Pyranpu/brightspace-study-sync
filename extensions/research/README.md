# Research & Literature Pipeline Extension (`research`)

First-party Brightspace Study Sync extension (v0.7.3) providing pure Python 3.10+ stdlib tools for scholarly literature discovery, Open Access PDF retrieval, Gate 2 PDF validation, and local Zotero citation export.

## Contents

- `extension.json`: Declarative `schema_version: "1.0"` manifest (`tier: "first_party"`, `category: "research"`, `default_enabled: true`).
- `scripts/paper_fetch.py`: Workspace scaffolding (`01-Base-Papers`, `02-Secondary-Sources`, `03-Discovery-Reports`, `drafts`), `.brightspace-sync/extensions.json` v1/v2 validation, Open Access and institutional API header retrieval, Gate 2 `%PDF-` magic-byte validation, and Omni/ILL/author-email fallback generation.
- `scripts/research_pipeline.py`: CrossRef/OpenAlex/Unpaywall verification and cascade planner, plus selective 3-tier Deep Research routing (`tier_0_skip`, `tier_1_consumer`, opt-in `tier_2_api`) with strict `03-Discovery-Reports` quarantine.
- `scripts/zotero_sync.py`: Read-only local Zotero desktop HTTP client (`http://127.0.0.1:23119/api` only, rejecting `localhost`), offline CSL-JSON drop-file fallback, and native Word OpenXML `ADDIN ZOTERO_ITEM CSL_CITATION` emitter.
- `tests/test_research_extension.py`: Manifest validation, compatibility shim parity, and direct CLI `--help` checks.

## CLI Commands

Validate the extension manifest:

```powershell
python scripts/extension_registry.py validate extensions/research
```

Run via the Extension Registry dispatcher:

```powershell
python scripts/extension_registry.py run research paper-fetch -- --help
python scripts/extension_registry.py run research research-pipeline -- --help
python scripts/extension_registry.py run research zotero-sync -- --help
```

Or invoke directly:

```powershell
python extensions/research/scripts/paper_fetch.py --check-extensions
python extensions/research/scripts/research_pipeline.py retrieve-plan --course-dir <course_dir> --input <draft_or_refs> --offline
python extensions/research/scripts/zotero_sync.py --query "slope stability" --csl-json library.csl.json
```

## Workspace and Strictness Contract

- **Quarantine**: All AI-generated discovery reports (`research_pipeline.py`) and unresolved/handoff fallback lists (`paper_fetch.py`) are routed to `03-Discovery-Reports/` with `active_for_query: false`, `is_primary_source: false`, and `is_discovery_quarantined: true` when updating `manifest.json`.
- **NotebookLM Isolation**: Extension outputs never inject internal project notes or discovery summaries into NotebookLM primary source lists.
- **Retrieval Policy**: Only Open Access APIs (OpenAlex, Unpaywall polite pool, arXiv), user-configured official publisher/library APIs (via environment variables never written to disk), and institutional Omni/ILL/browser handoffs are supported. `SCI_SOURCE_CHAIN` ships empty `()` by default.
- **Zotero Safety**: `zotero_sync.py` enforces `http://127.0.0.1:23119/api` and explicitly rejects `localhost`, remote hosts, non-HTTP schemes, and unexpected base paths.
- **Tier 2 API Opt-In**: `research_pipeline.py deep-research --tier tier_2_api` performs a dry run unless `--confirm-paid-api` is passed and `GEMINI_API_KEY` is set in the environment. No `--api-key` CLI flag is exposed.

## Compatibility Shims (v0.7.3)

Legacy entrypoints remain in place for v0.7.3 and are planned for removal in v1.0.0:

- `scripts/paper_fetch.py` -> `extensions/research/scripts/paper_fetch.py`
- `scripts/research_pipeline.py` -> `extensions/research/scripts/research_pipeline.py`
- `scripts/zotero_sync.py` -> `extensions/research/scripts/zotero_sync.py`

## Contributor Notes

- Keep all modules pure Python 3.10+ stdlib.
- Resolve repo root by walking upward from `Path(__file__).resolve().parent` to locate `plugin.json` and `scripts/` so direct and shim imports behave identically.
- Use ASCII hyphens instead of em or en dashes in docs and comments.
- Run the test suite without live network calls:

```powershell
python -m unittest tests/test_paper_fetch.py tests/test_research_pipeline.py tests/test_zotero_sync.py extensions/research/tests/test_research_extension.py -q
```
