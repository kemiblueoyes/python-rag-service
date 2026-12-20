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

Choose page placement, metadata, relationships, and scope-specific headings that preserve the approved documentation scope.

The scaffold must make the reader's tasks, decisions, and expected outcomes visible in the page structure. A reviewer should be able to assess whether the proposed structure covers the approved scope before any section is outlined or drafted.

Create the stub files and navigation. Stop.

Apply the [communication guidelines](../../reference/communication-guidelines.md) only to replies to the user, including the structure summary. Follow
the applicable documentation standards for page titles, headings, metadata, navigation labels, and cross-links, even when presenting them in chat.

## Inputs

- The approved documentation scope, including which new pages are needed and any approved relationships.
- The documentation impact assessment supporting the approved scope.
- The draft release note, when applicable.
- Access to the repository at the revision being documented.

Use the impact assessment and implementation evidence to inform structural decisions. The approved scope determines which documentation changes are authorized.

## Outputs

- Stub MDX files under `fern/docs/pages/`.
- Navigation updates in `fern/docs.yml` for ordinary pages.
- A summary of the structure: page purpose, boundaries, navigation placement, cross-links, and unresolved questions.

## Structure summary

### Proposed pages

For each page, report:

- Title
- Purpose and content boundary
- Content type
- File path
- Page ID
- Published site path
- Navigation placement
- Section headings
- Prerequisites, next steps, and related pages
- Material reader tasks and decisions represented by the structure
- Approved requirements grouped under broader headings or assigned to
  another page, with a brief rationale where the relationship isn't obvious

Keep this summary at the page and task level. Do not describe what
each section will contain.

### Affected existing documentation

- Relationship and cross-reference updates
- Release note dependencies
- Changes deferred to authoring
- Recommended changes outside the approved scope

### Verification

- Files created or modified
- Checks run and results
- Checks skipped and reasons
- Unresolved questions

## Boundaries

- Do not write section body prose, examples, or relationship blurbs.
- Do not outline or draft the page.
- Do not set `lifecycle_status` to `review` or `published`.
- Do not create a pull request, commit, or release.
- Do not continue into another documentation stage.
- Do not expand, reduce, merge, or otherwise change the approved documentation scope without human approval. Flag recommended scope changes and explain the rationale before implementing them.

If a proposed structural decision requires a change to the approved scope, stop before implementing the affected change. Report the recommendation, rationale, and decision required. Do not assume approval.

### Scaffolding and outlining

Scaffolding determines which sections the page needs, what each
section is called, and how the sections are ordered.

Outlining determines what information, instructions, examples,
explanations, and supporting evidence each section will contain.

During scaffolding:

- Use headings that identify specific reader tasks, decisions,
  concepts, or outcomes.
- Preserve meaningful distinctions between supported approaches,
  workflow stages, and responsibilities.
- Include technical terminology when it helps readers recognize
  the task or decision.
- Leave section bodies empty.

Do not add:

- Summaries of what each section will cover.
- Instructions or explanations beneath headings.
- Lists of points to cover during drafting.
- Examples, commands, parameter lists, or implementation notes.
- Authoring instructions or comments in the stub.

## Procedure

These steps must be done in order.

### Read the documentation map

Read the documentation map in `AGENTS.md` and use it to find existing coverage. Read `doc-infrastructure/README.md`, `doc-infrastructure/content-model.yml`, `doc-infrastructure/fern-platform-rules.md`, and the template in `doc-infrastructure/templates/` for the selected content type. Do not copy the map into the skill output.

Read the entire selected template, including comments, conditional instructions, required metadata, and section requirements, before creating the stub.

### Search for existing coverage

Search published pages, snippets, and navigation for existing coverage of the topic. If an existing page would better serve the reader, recommend updating that page instead of creating a new one. Explain the rationale and obtain human approval before changing the approved scope.

### Set boundaries for multiple pages

For more than one new page, establish each page's content boundaries, navigation order, and relationships before creating files. Identify potential duplication or overlap. Recommend merging, removing, or restructuring pages where appropriate, but obtain human approval before implementing changes to the approved scope.

### Identify section requirements

Review the approved documentation scope, impact assessment,
implementation evidence, and draft release note when applicable.

For each proposed page, identify the reader's goal and the distinct
tasks, decisions, concepts, and outcomes required to achieve it.

Consider, where applicable:

- Prerequisites and conditions the reader must verify.
- Inputs the reader must prepare or select.
- Supported approaches the reader can choose between.
- Decisions that require the reader's judgment.
- Actions performed by the reader and actions performed by the system.
- Distinct stages of the workflow.
- Validation failures, recovery tasks, and consequential limitations.
- Outputs the reader must review, verify, install, or use.
- Subsequent tasks that belong on another page.

Determine which items warrant their own headings, which belong
together, and which are supporting details for later authoring.

Preserve each material task or decision in the structure. Do not
combine distinct tasks merely to reduce the number of headings or
match the number of example steps in a template.

Use the selected content type to determine how these requirements
are expressed. A how-to should follow the reader's task sequence.
An explanation should follow the concepts and relationships the
reader needs to understand. A reference should organize information
around the reader's lookup needs.

Do not produce an outline or insert this analysis into the stub.

### Establish documentation relationships

Establish documentation relationships based on reader tasks, prerequisites, task sequence, and related concepts.

Account for every approved relationship and cross-reference change in the structure summary. Group changes by affected page and identify the corresponding new page ID or published site path. Do not omit approved changes because they are deferred to authoring.

- Review the affected passages and documentation dependencies identified in the impact assessment.
- Identify incoming and outgoing relationships for each new page.
- Check whether existing page relationships or cross-references need to change because of the proposed structure.
- Use registered page IDs for frontmatter relationships and published site paths for inline links.
- Record required updates to existing page content for the authoring stage. Do not rewrite existing page prose.
- Flag newly discovered changes outside the approved scope for human review.

Exclude planned inline destinations, prerequisites, and next steps from
`related_pages`. Reserve the field and the empty **Related pages** heading
for the same set of complementary pages. Omit both if none qualify. Record
the intended destinations in the handoff and leave link prose to authoring.

### Select metadata

Select metadata from the content model using the page's purpose, not passing mentions. Choose a stable page ID, content type, audience, topics, and components. Record proposed prerequisites, next steps, and related pages as page IDs.

### Choose scope-specific headings

Use headings that communicate the reader's actual task, decision,
or subject. Prefer concrete wording drawn from the approved scope
and verified implementation terminology.

For procedural headings:

- Start with an action verb.
- Name the object of the action.
- Include a condition, choice, or outcome when it materially
  changes what the reader must do.
- Distinguish preparation, execution, review, verification, and
  installation when they are separate reader tasks.
- Make supported alternatives visible when the reader must choose
  how to proceed.
- Give consequential human judgments their own heading when they
  require independent consideration.

A heading is too broad when a reader or subsequent author could
reasonably overlook an approved task or decision because the heading
does not identify it.

A heading is too detailed when it starts explaining how to perform
the task, enumerating individual fields or parameters, or describing
the contents of the section.

Use the number of headings the task requires. The number of steps
shown in a template is illustrative unless the template explicitly
requires a specific number.

Keep headings concise without removing information necessary to
distinguish the task.

### Verify structural coverage

Before creating files, compare the proposed headings with the
approved documentation scope, impact assessment, and applicable
release note.

Verify that:

- Every material reader task and decision within the page's approved
  scope is represented by a heading or a clearly identifiable part
  of the proposed structure.
- Supported alternatives are discoverable where readers need to
  choose between them.
- Important prerequisites and verification tasks are visible.
- Human decisions are distinguishable from automated behavior.
- Distinct workflow stages have not been combined in a way that
  obscures their purpose.
- The structure accounts for capabilities announced in the release
  note that this page is expected to explain.
- Existing pages retain responsibility for content outside the
  new page's boundary.
- No headings introduce unsupported behavior or expand the approved
  scope.
- Every heading can stand alone without explanatory text.

Revise the proposed structure when coverage is incomplete or
headings are unnecessarily generic.

Do not add section body content to compensate for an unclear or
incomplete heading.

### Create each page

Create each page with:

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

### Apply the template

Add the required subtitle and implement the headings selected
and verified in the preceding steps.

Follow the template's section order and required structural
components. Include optional and conditional sections only when
applicable to the approved scope.

Preserve the verified reader tasks, decisions, and distinctions
when applying the template. If a template requirement changes the
proposed structure, repeat structural coverage verification before
continuing.

Do not copy instructional comments, examples, placeholder text,
or relationship blurbs into the stub. Leave section bodies empty.

### Add navigation

Add an ordinary page to `fern/docs.yml` according to the proposed navigation order and reader task sequence. Paths in that file are relative to `fern/`, such as `docs/pages/get-started/quickstart.mdx`. Do not add a navigation entry for a changelog page; the changelog tab already includes `docs/pages/changelog`.

### Record release note dependencies

For each pending See link, record the verified page title and published path in the structure summary for authoring. Keep the page ID in the proposed page details. An inline destination does not belong in the release note's `related_pages` or **Related pages** section.

### Generate the last-modified date

Generate `last_modified` with the command in the Generated files section of `AGENTS.md`.

### Verify

Before presenting the structure summary, verify that:

- Every approved new page is accounted for.
- Page IDs and file paths are unique.
- Required metadata and applicable template headings are present.
- The scaffold preserves the material reader tasks, decisions,
  supported approaches, and outcomes identified during structural
  coverage verification.
- Navigation placement and page relationships are valid.
- Generated metadata is current.
- Every new page remains at `lifecycle_status: draft`.
- No section body content has been drafted.
- Repository changes are limited to authorized scaffolding and required generated artifacts.

Run `npm run lint:docs`, `uv run python -m rag_service.commands.documentation.validate_docs`, and the applicable generated-file freshness checks specified in `AGENTS.md`.

Do not run production validation. If a check fails because the scaffold intentionally contains incomplete content, report the failure and its cause. Do not draft content merely to satisfy validation.

Report checks performed, skipped checks, and unresolved issues.

## Stop

Stop and present the structure for human approval.
