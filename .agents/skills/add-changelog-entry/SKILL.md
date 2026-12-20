---
name: add-changelog-entry
description: >
  Add a Python RAG Service changelog entry in fern/docs/pages/changelog/
  from pull requests, commits, diffs, or user-provided context. Use for
  release notes about service features, fixes, and documentation contributor
  workflows, or to determine whether a change warrants a release note.
---

# Add a changelog entry

Create a concise, evidence-backed release note that follows the repository's
release-note template and documentation style guide.

Use the supplied evidence directly. This standalone skill does not require a
documentation impact assessment or another skill.

Apply the [communication guidelines](../../reference/communication-guidelines.md)
only to replies to the user. For documentation content, including
outlines, drafts, and metadata, follow the applicable documentation standards.

## Boundaries

- Only create or extend a release note and its required generated metadata.
- Flag internal publishing changes in the response. Leave
  `doc-infrastructure/CHANGELOG.md` unchanged.
- Keep publication approval separate from drafting as described in Step 6.

## Release note criteria

Classify each change by its effect on service users and documentation contributors.
A single pull request can contain changes in several categories.

- **Release note** — Include new, changed, or corrected service behavior,
  substantial improvements to how readers use the docs, and changes to how
  contributors author, review, validate, generate, preview, or publish docs.
- **Internal changelog** — Flag changes to the documentation build, deployment,
  or publishing process that have no observable effect on either audience.
- **Git history only** — Leave routine edits and other internal maintenance
  in Git history. These need neither entry.

| Change | Release note | Internal changelog |
|---|:---:|:---:|
| New API capability or corrected search behavior | Yes | No |
| New authoring skill or change to a skill’s expected output | Yes | No |
| Automated documentation drift detection | Yes | No |
| New validation check that contributors must pass | Yes | No |
| New required frontmatter field, content type, or template | Yes | No |
| Change or fix to a contributor’s preview or publishing workflow | Yes | No |
| CI stages the documentation differently without affecting contributors or readers | No | Yes |
| Internal change to how the site deploys with no change to contributor steps or published content | No | Yes |
| Validation script refactor with unchanged behavior | No | No |
| Internal prompt edit with unchanged skill behavior | No | No |
| Routine dependency update with no behavior or compatibility change | No | No |
| Typo, formatting fix, or clarification of an unchanged style rule | No | No |

## Step 1: Review repository instructions and guides

Follow `AGENTS.md`. Verify the repository path, branch, and existing changes
before editing. Preserve pre-existing work.

Read the current versions of:

- `doc-infrastructure/README.md` for page creation, generation, and validation.
- `doc-infrastructure/content-model.yml` for metadata and relationship rules.
- `doc-infrastructure/templates/release-note.mdx` for body structure and
  authoring instructions.
- The style guide (`style-guide`), technical accuracy, terminology, and Fern
  platform guides in `doc-infrastructure/`.
- Existing changelog entries, the page registry, and the changelog configuration
  in `fern/docs.yml`.

Read the full style guide before drafting. Apply its applicable rules to the
frontmatter text, headings, body, lists, links, and terminology. Use existing
entries for context, not as substitutes for the template or style guide. If
required guidance is missing or inaccessible, report the blocker rather than
silently substituting generic guidance.

## Step 2: Establish the change and its evidence

Use the supplied PRs, commits, diffs, or narrative to establish the scope.
Inspect PR descriptions, status, changed code, and relevant tests, or the
actual commit diff. Deduplicate overlapping evidence and exclude unrelated
changes unless the user requests a broader release summary.

Verify behavior against the implementation at the target revision. Distinguish
implemented changes from proposed work. A merged PR or commit does not prove
deployment or establish a release version.

For narrative-only input, use supported claims and flag unverified details.
Ask only for missing facts that materially affect the entry. Do not invent
versions, performance gains, compatibility guarantees, migration steps, or
resolved issues. Keep a compact mapping of substantive claims to evidence for
the review summary.

Verify breaking changes against the previous and current behavior. Check whether
existing callers or contributors must change a request, configuration, command,
page, or workflow to keep it working. A commit trailer alone is insufficient.

Apply the release note criteria before choosing a file. For contributor changes,
check the relevant skill, template, schema, command, or workflow and its tests.
If the evidence is incomplete, identify the missing fact before deciding.

If no change qualifies, report **No release note needed** with a brief reason
and supporting evidence. Flag any internal publishing changes separately.
Stop without modifying files or requesting publication approval. For mixed
changes, continue with only the qualifying changes and include internal
publishing recommendations in the review summary.

## Step 3: Choose the entry and metadata

Use `fern/docs/pages/changelog/YYYY-MM-DD.mdx`. Use the supplied release date
or, for a new draft, the user's current date and disclose that assumption.
The release date and generated `last_modified` date serve different purposes.

Inspect any existing entry at that path. Extend it only if it covers the same
release, preserving its ID and unrelated content. If it covers a different
release, clarify the date or grouping rather than overwriting it. When extending
a same-release entry, follow the current template for the added change instead
of copying retired headings from the existing page.

Choose a unique stable page ID, specific title, brief impact-focused subtitle,
and searchable description. Set `content_type: release_note` and include the
required `tags`. Select `topics`, `components`, and `audience` from the content
model. Consider `topic-release-history` if approved. Tags are release labels,
not necessarily topic values. Include `version` only if verified.

For a new entry, use the documented `create_doc_page` command to create the
frontmatter and update the registry. Add the subtitle, tags, and template body.
Do not rerun the command for an existing entry. Set new entries to
`lifecycle_status: draft` and preserve the lifecycle status of existing entries
unless a status change is requested and approved in Step 6.

## Step 4: Write the release note

Write the body by following the authoring instructions in
`doc-infrastructure/templates/release-note.mdx`. Apply
`doc-infrastructure/style-guide.md` and
`doc-infrastructure/technical-accuracy-rules.md` as you write. Do not restate
or invent body structure beyond that template.

Describe what changed and who it affects. Keep procedures in the linked docs.
When a new or updated page explains the change, place a See link immediately
after the description. Link directly to verified repository guides.
Exclude all See links from related reading. Never put placeholders in metadata.

Reserve `related_pages` and the **Related pages** section for complementary
reading. Exclude pages linked elsewhere on the page, including links to
individual sections, prerequisites, and next steps. List the same destinations
in both places, using registered IDs in frontmatter and published paths in
the section. Omit both when no pages qualify.

Fern supplies the H1. Remove placeholders and template comments before review.
Use registered page IDs for `related_pages` and verify each See link destination.
Flag stale related documentation without expanding the task into a documentation
rewrite. Keep evaluation results scoped to the specific runs and configurations.
Include source links in public prose only where useful to readers.

## Step 5: Review and validate the draft

Re-read the style guide and review the written entry against its applicable
rules. Correct violations before presenting the entry for review. Do not rely
on linting alone to establish style-guide compliance.

Check technical claims against the evidence, and verify template structure,
metadata, and related links.

Confirm the changelog configuration in `fern/docs.yml`. Do not add an ordinary
navigation entry for each release note. Regenerate the registry if needed and
generate `last_modified` using the documented commands. Do not hand-edit
generated output. Inspect generator diffs for unrelated changes.

Run:

- `npm run lint:docs`
- `uv run python -m rag_service.commands.documentation.validate_docs`

Fix failures introduced by the change. Inspect Git status and diff. Report the
checkout, branch, changed files, source scope, date assumptions, style-guide
review, validation results, and any unresolved evidence gaps or unavailable
checks. Leave changes unstaged and uncommitted unless requested otherwise.

## Step 6: Obtain approval and finalize

Present the reviewed entry and ask the user to approve it for publication.
Keep new entries in `draft` until the user approves. If revisions are requested,
make them and repeat Step 5 before requesting approval again.

After approval, resolve any outstanding factual or validation issues, set
`lifecycle_status: published`, regenerate metadata as required by the repository
guide, and run:

- `uv run python -m rag_service.commands.documentation.validate_docs --production`

Report the final lifecycle status and validation results. Do not report the
entry as publication-ready if production validation fails. Drafts must be
finalized or moved outside the published pages directory before merging, as
specified in the repository guide. A `published` lifecycle status does not
mean the entry has been deployed.
