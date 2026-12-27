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

Turn verified changes affecting service users or documentation contributors into a draft release note that follows the repository release-note template.

Apply the [communication guidelines](../../reference/communication-guidelines.md) only to replies to the user, including the review summary and explanations of why a release note is unnecessary. Follow the release-note template and applicable documentation standards for release-note content and
metadata, even when presenting them in chat.

## Inputs

- The documentation impact assessment, including the originating pull request, merged revision, release note determination, and implementation evidence references.
- Access to the repository at the revision being documented.

Retrieve and verify the relevant implementation evidence using the references in the assessment.

A merged pull request shows that the change is implemented. It does not show that the change has been deployed or released.

## Outputs

### Manual output (default)

Use the existing file editing, validation and review summary procedure unless
the caller explicitly requests automated JSON output. A PR number or a JSON
assessment alone does not select automated mode.

- A draft release note at `fern/docs/pages/changelog/YYYY-MM-DD.mdx`, with `lifecycle_status: review` when the note is ready for editorial and technical review, or
- A written outcome that no release note is needed, and no new file.

### Automated JSON output (explicit request only)

Return only a JSON object matching the [agent schema](../../../doc-infrastructure/agentic-workflow/wf-release-note.agent.v1.schema.json).
Use the supplied assessment, implementation at its merged revision, release
date and read-only view of the destination. Keep the release note decision
independent of individual findings. An assessment recommendation alone
does not authorize drafting. For local tests use a separate simulated
approval of the release note recommendation for that exact assessment.
Never supply or change decisions, scope, date, operation or destination in JSON.

Apply the eligibility, evidence, template, linking and editorial rules below.
In this mode replace all file creation, editing, metadata regeneration,
documentation validation and the manual summary with these steps:

1. Check the release date and existing note. Use the workflow date, which
   defaults to today. A merge does not establish a release date. For an
   occupied date require explicit confirmation of the same release.
2. Return `needs_clarification` with at least one blocking question for a
   date conflict, missing authorization to draft or insufficient evidence.
   If evidence contradicts an approved `needed` recommendation, return
   `needs_clarification`. Explain the conflict in `justification`, cite the
   evidence and ask the reviewer in `unresolved_questions` whether to proceed.
   Never use `not_needed` to override that approval.
   Return `not_needed` for nonqualifying changes and explain any internal
   changelog relevance. Both outcomes require null `content` and no placeholders.
3. For `drafted`, return the entire proposed MDX page as `content`, including
   frontmatter, a provisional ISO `last_modified` date and
   `lifecycle_status: review`. Preserve the ID and existing material when
   extending a note. A review proposal never changes a live page's status.
4. Give a `justification` for every outcome. Cite implementation passages in
   `evidence` and documentation sources in `related_documentation` using
   merged-revision paths, inclusive lines and commit links. Explain unavailable
   links in their descriptions. Record each exact template See placeholder
   in `unresolved_placeholders` with its one-based line in the decoded MDX
   (opening delimiter is line 1) and `intended_destination`. A planned link
   does not block a draft. Reserve `unresolved_questions` for blockers.
   Record verification gaps in `limitations`. Use empty arrays where applicable.
5. Stop at JSON. Do not run page creation or write files. Do not claim that
   lint or documentation validation passed without running those checks.

## Boundaries

- Do not create, approve, or merge a pull request.
- Do not publish a release or set `lifecycle_status: published`.
- Do not start scaffolding, page authoring, or review.
- Do not invent a version, performance claim, compatibility guarantee, or migration step.
- Do not update `doc-infrastructure/CHANGELOG.md`.

## Release note criteria

Create release notes for changes that introduce, modify, or fix
capabilities available to service users or documentation contributors.

For documentation infrastructure changes, use the following criteria:

- **Release notes:** Changes that affect how contributors author,
  review, validate, generate, or publish documentation.
- **Internal changelog:** Changes to internal documentation build,
  deployment, and publishing processes that have no observable effect
  on users or contributors.
- **Neither:** Routine maintenance, editorial corrections, and internal
  implementation changes unrelated to publishing. These remain in Git history.

| Change | Release note | Internal changelog |
|---|:---:|:---:|
| New documentation authoring skill | Yes | No |
| New automated documentation drift detection workflow | Yes | No |
| New documentation validation capability | Yes | No |
| New required frontmatter field affecting contributors | Yes | No |
| Change to an existing skill's capabilities or expected output | Yes | No |
| New documentation content type or template | Yes | No |
| Change to how contributors preview or publish documentation | Yes | No |
| Breaking change to an existing documentation workflow | Yes | No |
| Bug fix affecting documentation authoring, validation, or publishing | Yes | No |
| Internal refactoring of a documentation validation script without changing behavior | No | No |
| CI configuration change without an observable effect on contributors | No | Yes |
| Internal agent prompt update without changing capabilities | No | Yes |
| Dependency update without changes to functionality or compatibility | No | Yes |
| Rewording a style guide rule without changing its meaning | No | No |
| Correction to a typo in a guide | No | No |
| Minor formatting or editorial corrections | No | No |

This skill does not update the `doc-infrastructure/CHANGELOG.md`.

## Procedure

In manual mode, follow the full procedure through the review summary. In automated mode, apply the read-only substitutions above.

These steps must be done in order.

### Read the repository guidance

Read `AGENTS.md`, including the documentation map and the Generated files section. Read `doc-infrastructure/README.md` for where changelog files go and how to validate them. Read `doc-infrastructure/templates/release-note.mdx`, `doc-infrastructure/content-model.yml`, `doc-infrastructure/terminology.md`, and `doc-infrastructure/fern-platform-rules.md`. The release-note template governs the body.

### Inspect the change

Inspect the pull request, diff, and tests. Classify each change according to the Release note criteria.

### Verify a breaking change

Treat a breaking change as verified only when the implementation removes or renames an API field, endpoint, configuration key, command, or default that existing callers rely on, or when a migration is required. A commit trailer is a lead, not proof.

### Stop when no release note is needed

If the impact assessment and implementation evidence show no change that qualifies under the Release note criteria, stop. Report **No release note needed**, with the evidence. Identify any changes that belong in the internal changelog. Do not create a file.

### Choose the changelog file

Choose `fern/docs/pages/changelog/YYYY-MM-DD.mdx`. Use the supplied release date. If no date is supplied, use the current date and say that this is an assumption. If that file already documents the same release, extend it and keep its page ID. Follow the current template for the added change instead of copying retired headings from the existing page. If it documents a different release, ask which date to use.

### Create the page

For a new page, create the frontmatter with `uv run python -m rag_service.commands.documentation.create_doc_page` using values from the content model. Then add the subtitle, tags, and the template body. Set `content_type: release_note`. Do not add a navigation entry; the changelog tab in `fern/docs.yml` already includes the directory.

### Read the writing guides

Read `doc-infrastructure/style-guide.md` and `doc-infrastructure/technical-accuracy-rules.md` before drafting.

### Write the body

Write the body by following the authoring instructions in `doc-infrastructure/templates/release-note.mdx` and by applying both guides as you write. Use the style guide for wording and the technical-accuracy rules for every claim about behavior, requirements, and limitations. Revise any sentence that conflicts with either guide before review. This skill does not publish the note, so the review draft must already match the template's finished form.

When the release note references documentation that has not yet been created, do not invent a page ID or published site path. Use the template’s inline See placeholder only. Never put placeholder IDs in metadata. Identify each unresolved documentation reference in the review summary for resolution during subsequent documentation stages.

Reserve `related_pages` and the **Related pages** section for complementary
reading. Exclude pages linked elsewhere on the page, including links to
individual sections, prerequisites, and next steps. List the same destinations
in both places, using registered IDs in frontmatter and published paths in
the section. Omit both when no pages qualify. Apply this rule across all changes in the note, including See links.

### Mark the note ready for review

When the note is complete and ready for editorial and technical review, set `lifecycle_status: review`. That status is readiness for review, not approval.

### Validate the note

Regenerate `last_modified` with the command in the Generated files section of `AGENTS.md`. Run `npm run lint:docs` and `uv run python -m rag_service.commands.documentation.validate_docs`. Do not run production validation. Fix failures introduced by the note.

## Summarize and stop

In the review summary, link the originating pull request and the implementation evidence for each substantive claim. Put a source link in the public page only when it helps the reader.

Leave the result uncommitted unless a commit is requested. Stop after the review summary.
