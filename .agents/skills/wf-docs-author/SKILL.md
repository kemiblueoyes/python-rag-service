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

Apply the [communication guidelines](../../reference/communication-guidelines.md) only to replies to the user. Follow the applicable documentation standards for outlines, drafts, documentation updates, and metadata, even when presenting them in chat.

## Inputs

Name the mode before editing. The inputs are:

- **Update:** The approved documentation scope, implementation evidence, and approved structure summary when new pages affect existing documentation.
- **Outline:** The approved structure, including the scaffolded pages and structure summary, and implementation evidence.
- **Draft:** The approved structure, implementation evidence, and the approved outline when one exists.

Retrieve and verify the relevant implementation evidence using references from the documentation impact assessment.

## Outputs

In every mode, include a direct Markdown link in the final response to each file you created or updated during the task, including generated files. Use the file's absolute path in the checkout you edited. If you group files in a table or list, link each file individually. Use descriptive link text such as the page title or repository-relative path.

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

### Reassess page metadata

After substantive edits, compare every applicable field on each authored page
with the resulting content, the approved structure, the content model, and the
template. Include unchanged fields even when the page's scope stays the same.

Check the stable ID, title, subtitle, description, content type, audience,
topics, components, related terms, and type-specific fields. Look for missing
or obsolete values. Compare prerequisites, next steps, and related pages with
their visible sections and the reader's task at each destination. Recheck the
whole page after adding or moving links.

Reserve `related_pages` and the **Related pages** section for complementary
reading. Exclude pages linked elsewhere on the page, including links to
individual sections, prerequisites, and next steps. List the same destinations
in both places, using registered IDs in frontmatter and published paths in
the section. Omit both when no pages qualify.

- **Update and draft:** Before setting `lifecycle_status: review`, correct
  discrepancies within the approved scope, including pre-existing ones.
  Report any correction that would require changing an unapproved page or
  expanding the scope.
- **Outline:** Compare the proposed coverage with the scaffold metadata.
  Report discrepancies with the outline. Preserve the approved structure
  and relationships and keep the page at `draft`.

### Regenerate and validate

After substantive MDX edits, regenerate `last_modified` with the command in `AGENTS.md`. Run `npm run lint:docs` and `uv run python -m rag_service.commands.documentation.validate_docs`. Do not run production validation. Fix failures introduced by the change. Leave edits uncommitted unless a commit is requested.

## Update mode

Edit the approved existing pages and the other approved surfaces, including metadata, navigation, snippets, terminology, and repository documentation. Keep page IDs stable. When a filename, URL, or navigation location changes, update `fern/docs.yml` and incoming links. Use published site paths for inter-page links.

Apply approved relationship and cross-reference changes identified in the structure summary. Replace each inline release-note placeholder with the verified title and published path. Exclude that destination from related reading. Preserve the approved release note's substantive content unless further changes are authorized.

Keep each applicable MDX page at `draft` during the edit. When the update is ready for editorial and technical review, set that page to `lifecycle_status: review`. Readiness is not approval. Stop.

## Outline mode

Write a section-by-section outline into the approved stub. Follow the content-type template. Use the scaffold headings. Under each heading, state briefly what the section will cover, which evidence supports it, and which questions are unresolved. Do not write the full section.

Inside each section, use this format:

- **Coverage**: 
- **Evidence**: 
- **Open questions**:

Identify supporting evidence using repository-relative file paths and relevant line ranges, symbols, or section names. References must be specific enough for a subsequent authoring agent to locate and verify the evidence independently.

Leave `lifecycle_status: draft`. Present the outline and stop. Do not draft the page.

## Draft mode

Expand the approved scaffold, and the approved outline when one was supplied, into the page body. Follow the template and the style, terminology, technical-accuracy, and Fern rules. Link to an existing page instead of repeating a procedure that page owns.

Keep `lifecycle_status: draft` while writing. When the draft is ready for editorial and technical review, set `lifecycle_status: review`. Present unverified claims and unresolved questions. Stop.
