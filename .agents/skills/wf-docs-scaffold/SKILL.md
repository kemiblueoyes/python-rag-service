---
name: wf-docs-scaffold
description: >
  Scaffold one or more Python RAG Service documentation stubs from an approved
  documentation scope. Use when new Fern pages are needed and the structure
  should be reviewed before an outline or draft. Creates frontmatter, scope-specific
  headings, navigation, and cross-links, then stops.
---

# Documentation scaffold

Create documentation stubs from an approved scope so a person can review the structure before any page is outlined or drafted.

## Responsibility

Choose page placement, metadata, and template headings. Create the stub files and navigation. Stop.

## Inputs

The approved documentation scope, including which new pages are needed and any approved relationships.

## Outputs

- Stub MDX files under `fern/docs/pages/`.
- Navigation updates in `fern/docs.yml` for ordinary pages.
- A summary of the structure: page purpose, boundaries, navigation placement, cross-links, and unresolved questions.

## Boundaries

- Do not write section body prose, examples, or relationship blurbs.
- Do not outline or draft the page.
- Do not set `lifecycle_status` to `review` or `published`.
- Do not create a pull request, commit, or release.
- Do not continue into another documentation stage.

## Procedure

1. Read the documentation map in `AGENTS.md` and use it to find existing coverage. Read `doc-infrastructure/README.md`, `doc-infrastructure/content-model.yml`, `doc-infrastructure/fern-platform-rules.md`, and the template in `doc-infrastructure/templates/` for the selected content type. Do not copy the map into the skill output.
2. Search published pages, snippets, and navigation for the same topic. If an existing page covers it, recommend an update and do not create a stub.
3. For more than one new page, state each page's content boundary, navigation order, and overlap before creating files. Drop or merge a page that would duplicate another.
4. Select metadata from the content model using the page's purpose, not passing mentions. Choose a stable page ID, content type, audience, topics, and components. Record proposed prerequisites, next steps, and related pages as page IDs.
5. Create each page with:

```bash
uv run python -m rag_service.commands.documentation.create_doc_page \
  --id <PageId> \
  --title "<title>" \
  --description "<description>" \
  --content-type <content_type> \
  --topics <topic> \
  --audience <audience> \
  --path fern/docs/pages/<section>/<page-slug>.mdx
```

The command sets `lifecycle_status: draft`, rejects an existing path or reused ID, and regenerates `doc-infrastructure/page-registry.yml`. It does not add a subtitle, date, template body, or navigation entry. Optional flags are `--components`, `--prerequisites`, `--next-steps`, and `--related-pages`.

6. Add the required `subtitle`. Add headings only. Follow the selected template's section order. Keep required sections. Include an optional section only when the approved scope needs it. Replace a placeholder label, such as "Action-oriented step title" or "Semantic reference section", with a short heading that names that section for this page. Do not copy the template's instructions, examples, or link blurbs. Leave the section bodies empty.
7. Add an ordinary page to `fern/docs.yml` beside the nearest existing page. Paths in that file are relative to `fern/`, such as `docs/pages/get-started/quickstart.mdx`. Do not add a navigation entry for a changelog page; the changelog tab already includes `docs/pages/changelog`.
8. Cross-links in frontmatter use registered page IDs. Any link in the stub uses a published site path, not a `.md` or `.mdx` path.
9. Generate `last_modified` with the command in the Generated files section of `AGENTS.md`.

Keep every new stub at `lifecycle_status: draft`. Present the structure summary and stop.
