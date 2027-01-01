# Repository guidance

Python RAG Service indexes documentation, retrieves evidence, and generates answers with citations. The Python service lives in `src/rag_service/`; the reference WordPress client lives in `clients/wordpress/`.

All paths below are relative to the repository root. Run commands from that root.

## Documentation map

Use this map to start discovery, then search for additional docs and examples related to the task. Verify these paths and their claims against the current tree. This map is not an exhaustive inventory or evidence that the docs are current.

| Documentation surface | Location | Implementation or evidence to compare |
| --- | --- | --- |
| Project overview and developer setup | `README.md` | `pyproject.toml`, `package.json`, `.github/workflows/ci.yml` |
| Published guides, tutorials, reference prose, and release notes | `fern/docs/pages/` | Relevant modules in `src/rag_service/`, commands, and tests |
| Site navigation | `fern/docs.yml` | Page sources and navigation targets |
| Shared content | `fern/docs/snippets/` | Pages that include each snippet and the implementation its claims describe |
| Indexing and content ingestion | `fern/docs/pages/index-content/`, `fern/docs/pages/architecture/indexing-pipeline.mdx` | `src/rag_service/indexing/`, `src/rag_service/processing/` (chunking), `src/rag_service/embeddings/`, `src/rag_service/vectorstores/`, `src/rag_service/commands/index_wordpress.py`; `tests/indexing/`, `tests/processing/`, `tests/embeddings/`, `tests/vectorstores/`, `tests/commands/test_index_wordpress.py` |
| Retrieval and search | `fern/docs/pages/search-answer/overview.mdx`, `fern/docs/pages/search-answer/search-documentation.mdx`, `fern/docs/pages/search-answer/build-search-experience-with-rag-api.mdx`, `fern/docs/pages/architecture/retrieval-pipeline.mdx` | `src/rag_service/retrieval/` (hybrid fusion and the support cutoff), `src/rag_service/lexical/`, `src/rag_service/reranking/`, `src/rag_service/api/routes/search.py`; `tests/retrieval/`, `tests/lexical/`, `tests/reranking/`, `tests/api/test_search.py` |
| Answer generation and grounding | `fern/docs/pages/search-answer/generate-grounded-answers.mdx`, `fern/docs/pages/architecture/answer-generation-and-citations.mdx` | `src/rag_service/generation/` (answer generation, evidence sufficiency, grounding prompts, and citation validation), `src/rag_service/api/routes/answer.py`; `tests/generation/`, `tests/api/test_answer.py` |
| Public API contract and examples | `fern/openapi.yml`, `fern/docs/pages/api/` | `src/rag_service/api/` routes, models, authentication, and errors; `tests/api/` |
| Configuration and setup examples | `.env.example`, `fern/docs/pages/get-started/`, `fern/docs/pages/reference/configuration-reference.mdx` | `src/rag_service/config.py`, provider factories, and settings consumers |
| CLI usage and command examples | Examples throughout the guides; Command-line help text defined in `src/rag_service/commands/` | Command implementations and their tests; inspect side effects before running commands |
| Operations and automation | `fern/docs/pages/operations/`, `automation/n8n/policies/README.md` | `src/rag_service/operations/`, workflow exports and policies in `automation/n8n/` |
| WordPress integration | `fern/docs/pages/integrate/` | `clients/wordpress/` implementation and tests; `src/rag_service/connectors/wordpress/` for content ingestion |
| Architecture, decisions, and roadmap | `docs/design/`, `docs/design/adr/`, `fern/docs/pages/architecture/` | Current implementation and tests; distinguish planned behavior from implemented behavior |
| Evaluation methods and example datasets | `fern/docs/pages/evaluate/`, `docs/evaluation/` | `src/rag_service/evaluation/`, evaluation commands and example datasets |
| Documentation maintenance and standards | `doc-infrastructure/README.md`, `doc-infrastructure/` | `src/rag_service/commands/documentation/`, `scripts/`, `styles/`, `.vale.ini` |
| Internal documentation publishing change history | `doc-infrastructure/CHANGELOG.md` | Changes to documentation build, deployment, and publishing processes that have no observable effect on users or contributors |
| Glossary, terminology, and accepted vocabulary | `docs/data/glossary.yml` (including its header comment), `doc-infrastructure/terminology.md`, `styles/config/vocabularies/RAGService/manual-accept.txt` | Current implementation, established terminology, documentation usage, and published glossary terms  |
| Agent instructions and skills | `AGENTS.md`, `.agents/skills/` | Repository structure, implementation, documentation standards, commands, and workflow behavior |

## Documentation changes

- Before editing documentation content, including small updates, review and apply:
  - `doc-infrastructure/technical-accuracy-rules.md`
  - `doc-infrastructure/style-guide.md`
  - `doc-infrastructure/fern-platform-rules.md`
  - `doc-infrastructure/terminology.md`
- Before authoring a new page or restructuring published docs, also read
  `doc-infrastructure/README.md` for setup, page creation, metadata, generation,
  and validation. Follow `doc-infrastructure/content-model.yml` and the
  applicable template in `doc-infrastructure/templates/`.
- Fern creates the page H1: start MDX bodies at H2. Use published site paths for
  inter-page MDX links. Keep page IDs stable and update navigation and affected
  links when moving a page.
- Check behavior claims against the implementation. For an audit-only request, report mismatches without changing  docs or regenerating outputs. Cite both the documentation and the implementation evidence, and state coverage limits.
- [Classify each change by its effect](doc-infrastructure/README.md#add-a-changelog-entry).
  Write release notes for new, changed, or corrected service behavior,
  substantial improvements for readers, and changes to contributor workflows.
  Reserve `doc-infrastructure/CHANGELOG.md` for documentation build, deployment,
  or publishing changes that readers and contributors can't observe. Leave
  routine edits and other internal maintenance in Git history.

## Generated files

Edit the source and regenerate outputs when making changes; do not patch generated
outputs directly. The following commands write files. For an audit, use their
`--check` variants instead, with dependencies already available.

| Output | Source | Regenerate command |
| --- | --- | --- |
| `doc-infrastructure/agentic-workflow/docs-review.v1.schema.json` | `uv run python -m scripts.docs_review schema` |
| `doc-infrastructure/agentic-workflow/wf-release-note*.v1.schema.json` | `scripts/release_note_models.py` | `uv run python -m scripts.release_note schema` |
| `doc-infrastructure/agentic-workflow/wf-docs-impact*.v1.schema.json` | `scripts/docs_impact_models.py` | `uv run python -m scripts.docs_impact schema` |
| `fern/openapi.yml` | FastAPI app, routes, and models in `src/rag_service/api/` | `uv run python -m rag_service.commands.generate_openapi` |
| `doc-infrastructure/page-registry.yml` | Active MDX page metadata and API page IDs in the registry command | `uv run python -m rag_service.commands.documentation.update_page_registry` |
| `fern/docs/pages/reference/glossary.mdx`, `styles/config/vocabularies/RAGService/accept.txt` | `docs/data/glossary.yml`, `styles/config/vocabularies/RAGService/manual-accept.txt` | `uv run python scripts/generate_glossary.py` |

For authored page date metadata, use
`uv run python -m rag_service.commands.documentation.update_last_modified`.
The glossary generator owns the glossary page's date, based on changes to the
parsed `terms` data in `docs/data/glossary.yml`. Comments and top-level metadata
do not advance that date; source schema validation still applies.

## Validation

Choose checks relevant to the change and report what ran, what failed, and what could not be checked. Tool installation is documented in `doc-infrastructure/README.md`; CI setup is in `.github/workflows/ci.yml`.

| Change | Check |
| --- | --- |
| Published MDX pages and MDX templates | `npm run lint:docs` |
| Published docs, metadata, or generated documentation | `uv run python -m rag_service.commands.documentation.validate_docs` |
| Publication readiness | Same documentation validation command with `--production` |
| [Release note schemas](doc-infrastructure/README.md#validate-a-structured-release-note) | `uv run python -m scripts.release_note schema --check` |
| [Automated impact workflow](doc-infrastructure/README.md#run-the-automated-impact-assessment) | `uv run pytest tests/scripts` and `actionlint .github/workflows/docs-intake.yml`. Use offline responses and keep paid execution disabled during tests. |
| [Documentation review](doc-infrastructure/README.md#review-a-documentation-assessment) | Run `uv run python -m scripts.docs_review schema --check`, `uv run pytest tests/scripts` and `actionlint .github/workflows/docs-{intake,review}.yml`. Mock all Issue writes and keep real decisions outside the repository. |
| [Documentation Issue management](doc-infrastructure/README.md#manage-documentation-issues) | Run `uv run pytest tests/scripts` and `actionlint .github/workflows/docs-intake.yml`. Use `python -m scripts.docs_issue preview` for saved assessments. Keep real artifacts outside the repository and mock GitHub writes. |
| [Documentation impact schemas](doc-infrastructure/README.md#validate-a-structured-documentation-impact-assessment) | `uv run python -m scripts.docs_impact schema --check` |
| Python behavior | `uv run pytest` (or relevant tests for a focused change) |
| Python lint and types | `uv run ruff check .` and `uv run mypy` |
| WordPress client JavaScript | `npm run test:wordpress-client` |

Documentation validation requires Python and npm dependencies, Fern CLI, and Vale. `npm test` is a placeholder that exits with failure; use the named checks above.

## Keeping this guidance useful

If your changes move documentation, change how files are generated, or change validation commands, update the relevant guidance in this file. Whenever you change this file, tell the person you are working with what changed and why in your final response or handoff summary.

Keep detailed procedures in their existing guides and reusable audit procedures in
skills. Keep this file focused on durable repository guidance.
