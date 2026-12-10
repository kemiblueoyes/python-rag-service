---
name: wf-docs-author
description: >
  Update, outline, or draft Python RAG Service documentation from an approved
  scope and implementation evidence. Use for one explicit mode: update existing
  documentation, outline a scaffolded page, or draft a page from an approved
  scaffold and optional approved outline. Stops at the end of the selected mode.
---

# Documentation author

Apply an approved documentation scope in one mode, then stop.

## Responsibility

Make the documentation changes the approved scope authorizes. Verify technical claims against implementation evidence.

## Inputs

Name the mode before editing. The inputs are:

- **Update:** the approved scope and implementation evidence.
- **Outline:** the approved structure and implementation evidence.
- **Draft:** the approved structure, implementation evidence, and the approved outline when one exists.

## Outputs

- **Update:** edited documentation files.
- **Outline:** a section outline in the stub, plus evidence and unresolved questions.
- **Draft:** drafted page content.

## Boundaries

- Run only the requested mode. Do not continue from outline into draft, or from draft into publication.
- Do not set `lifecycle_status: published`.
- Do not approve the work, create a pull request, or merge.
- Do not invent commands, configuration, API behavior, or example output.
- Do not apply a terminology or glossary decision that was not in the approved scope. Report it for the same final review. Do not open a separate approval step.
- Do not hand-edit generated outputs. Follow the Generated files section of `AGENTS.md`.

## Shared procedure

Read `AGENTS.md`, including the documentation map and the Generated files section. Use the map to find the affected surfaces. Do not paste the map into the page or the summary.

Read the applicable guides in `doc-infrastructure/`: the content model, the selected template, `technical-accuracy-rules.md`, `style-guide.md`, `terminology.md`, and `fern-platform-rules.md`.

`lifecycle_status` applies only to authored MDX pages under `fern/docs/pages/` that already use that field. While creating or updating one of those pages, set `draft`. Move an existing `published` page back to `draft` when the edit starts. Do not add `lifecycle_status` to snippets, Markdown, YAML, skill files, or other non-page files.

Apply glossary and terminology changes only when the approved scope includes them. Edit `docs/data/glossary.yml`, including its header comment when that comment is part of the approval, `doc-infrastructure/terminology.md`, and `styles/config/vocabularies/RAGService/manual-accept.txt` for an approved spelling allowance. Then run `uv run python scripts/generate_glossary.py`. Do not edit `fern/docs/pages/reference/glossary.mdx` or `styles/config/vocabularies/RAGService/accept.txt` by hand.

If an approved API documentation change depends on application source that is not already authorized, report that requirement and do not edit application code. When the application source is already authorized, regenerate `fern/openapi.yml` with the command in `AGENTS.md`.

After substantive MDX edits, regenerate `last_modified` with the command in `AGENTS.md`. Run `npm run lint:docs` and `uv run python -m rag_service.commands.documentation.validate_docs`. Do not run production validation. Fix failures introduced by the change. Leave edits uncommitted unless a commit is requested.

## Update mode

Edit the approved existing pages and the other approved surfaces, including metadata, navigation, snippets, terminology, and repository documentation. Keep page IDs stable. When a filename, URL, or navigation location changes, update `fern/docs.yml` and incoming links. Use published site paths for inter-page links.

Keep each applicable MDX page at `draft` during the edit. When the update is ready for editorial and technical review, set that page to `lifecycle_status: review`. Readiness is not approval. Stop.

## Outline mode

Write a section-by-section outline into the approved stub. Follow the content-type template. Use the scaffold headings. Under each heading, state briefly what the section will cover, which evidence supports it, and which questions are unresolved. Do not write the full section.

Leave `lifecycle_status: draft`. Present the outline and stop. Do not draft the page.

## Draft mode

Expand the approved scaffold, and the approved outline when one was supplied, into the page body. Follow the template and the style, terminology, technical-accuracy, and Fern rules. Link to an existing page instead of repeating a procedure that page owns.

Keep `lifecycle_status: draft` while writing. When the draft is ready for editorial and technical review, set `lifecycle_status: review`. Present unverified claims and unresolved questions. Stop.
