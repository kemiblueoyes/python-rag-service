---
name: wf-release-note
description: >
  Draft a Python RAG Service release note for one merged product pull request,
  or record that no release note is needed. Use with an approved documentation
  impact assessment and implementation evidence. The result stays ready for
  human review and is not published.
---

# Release note

Write one evidence-backed release note for a single merged product change, or state that no release note is needed.

## Responsibility

Turn verified user-facing changes into a draft changelog page that follows the repository release-note template.

## Inputs

- The documentation impact assessment.
- Implementation evidence: the pull request, commits, diff, tests, and current code at the revision being documented.

A merged pull request shows that the change is implemented. It does not show that the change has been deployed or released.

## Outputs

- A draft release note at `fern/docs/pages/changelog/YYYY-MM-DD.mdx`, with `lifecycle_status: review` when the note is ready for editorial and technical review, or
- A written outcome that no release note is needed, and no new file.

## Boundaries

- Do not create, approve, or merge a pull request.
- Do not publish a release or set `lifecycle_status: published`.
- Do not start scaffolding, page authoring, or review.
- Do not invent a version, performance claim, compatibility guarantee, or migration step.
- Exclude internal-only work, including documentation tooling, unless it changes what a consumer of the service must do.

## Procedure

1. Read `AGENTS.md`, including the documentation map and the Generated files section. Read `doc-infrastructure/README.md` for changelog placement and validation. Read `doc-infrastructure/templates/release-note.mdx`, `doc-infrastructure/content-model.yml`, and the style, technical-accuracy, terminology, and Fern platform guides in `doc-infrastructure/`.
2. Inspect the pull request, diff, and tests. Keep user-facing behavior. Drop internal-only changes.
3. Treat a breaking change as verified only when the implementation removes or renames an API field, endpoint, configuration key, command, or default that existing callers rely on, or when a migration is required. A commit trailer is a lead, not proof.
4. If the impact assessment and the evidence show no user-facing change, stop. Report **No release note needed**, with the evidence. Do not create a file.
5. Choose `fern/docs/pages/changelog/YYYY-MM-DD.mdx`. Use the supplied release date. If no date is supplied, use the current date and say that this is an assumption. If that file already documents the same release, extend it and keep its page ID. If it documents a different release, ask which date to use.
6. For a new page, create the frontmatter with `uv run python -m rag_service.commands.documentation.create_doc_page` using values from the content model. Then add the subtitle, tags, and the template body. Set `content_type: release_note`. Include `version` only when it is verified. Do not add a navigation entry; the changelog tab in `fern/docs.yml` already includes the directory.
7. Write the template sections in order. **What's changed** and **Related documentation** are required. Include **Breaking changes**, **Upgrade or migration**, and **Known limitations** only when the evidence supports them. Fern supplies the H1. Use published site paths for related links.
8. Keep `lifecycle_status: draft` while writing. When the note is complete and ready for editorial and technical review, set `lifecycle_status: review`. That status is readiness for review, not approval.
9. Regenerate `last_modified` with the command in the Generated files section of `AGENTS.md`. Run `npm run lint:docs` and `uv run python -m rag_service.commands.documentation.validate_docs`. Do not run production validation. Fix failures introduced by the note.

In the review summary, link the originating pull request and the implementation evidence for each substantive claim. Put a source link in the public page only when it helps the reader.

Leave the result uncommitted unless a commit is requested. Stop after the review summary.
