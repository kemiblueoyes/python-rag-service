---
name: wf-docs-impact
description: >
  Produce a read-only documentation impact assessment for one merged product
  pull request, or for an explicit manual audit scope, in the Python RAG
  Service repository. Use when deciding whether documentation, a release note,
  or glossary and terminology changes are needed after a product change. Does
  not edit files and does not start later documentation work.
---

# Documentation impact

Assess whether a merged product pull request, or a stated manual scope, requires documentation changes. Report evidence, classification, severity, and unresolved questions for a documentation author.

## Responsibility

Compare the change with current documentation. Stay read-only.

## Inputs

- A merged product pull request and the repository, or an explicit manual audit scope.
- The repository checkout to inspect. State the path and revision you used.

If the scope is missing, ask for the pull request or the change boundary. Do not expand the task into a whole-repository audit.

## Outputs

A written impact assessment. Do not create or edit files.

## Boundaries

- Do not modify documentation, skills, or implementation files.
- Do not create a pull request, issue, commit, or release.
- Do not approve documentation or set `lifecycle_status`.
- Do not start release-note writing, scaffolding, authoring, or review.
- Do not run `docs_drift.py`. Its link and environment checks do not match this repository's published paths or Pydantic settings.

## Discovery

Read the documentation map in `AGENTS.md`. Assess every mapped surface for relevance to the change, then inspect the affected surfaces. When the change is not covered by a mapped row, search additional repository locations and say which ones. Do not copy the map into the assessment.

For a missing document, name the expected location and the mapped surfaces you checked.

Read the Generated files section of `AGENTS.md` before recommending an edit to a generated output. Name the source file and the regeneration command. Do not recommend a hand edit of a generated file.

## Comparison

Ground every finding in both sides: the implementation, configuration, tests, or other source of truth, and the documentation that is stale or missing. A line citation must be a line that contains the identifier or sentence you name.

Separate confirmed drift from an inference. Distinguish current behavior from plans and from recorded evaluation results. Flag unresolved questions instead of inventing technical details.

Classify the pull request and each finding as **Needed**, **Potentially needed**, or **Not needed**. Say whether each needed change is an update to existing documentation or a new page. Say whether a release note is needed, and why. Recommend glossary or terminology additions when readers need a new or changed term. Include the glossary source header comment when that comment would need to change.

Prefer user-impacting gaps over wording preferences.

## Severity and confidence

Judge severity by reader impact. Do not assign it from the finding type.

- **P0:** Following the documentation could cause an outage, data loss, security exposure, credential mishandling, or a broken deploy.
- **P1:** The gap blocks setup, release, API integration, migration, or a common task.
- **P2:** Stale or missing documentation is likely to mislead a reader.
- **P3:** Lower-risk cleanup or polish.

State confidence separately as **confirmed**, **likely**, or **unverified**.

## Assessment

Use this structure:

```markdown
**Documentation impact: <scope>**

No files were edited. Classification: <Needed | Potentially needed | Not needed>.
Release note: <needed | not needed | uncertain>. <one-sentence reason>.

### Findings

1. **<severity> — <title>.** Confidence: <confirmed | likely | unverified>.
   Classification: <Needed | Potentially needed | Not needed>.
   Change type: <update existing | new page | none>.
   Drift: <what the docs say or omit, and what the implementation does>.
   Impact: <who is misled or blocked>.
   Evidence: implementation `<path>:<line>`; documentation `<path>:<line>` or expected location.
   Surfaces checked: <mapped surfaces, plus any additional locations>.
   Recommended change: <specific direction>.
   Unresolved: <question, or none>.

### Glossary and terminology

- <recommended addition or revision, with evidence; or none>

### Checks

- <command and result, or check not run and why>
```

If nothing is needed, say so and list residual risk, including generated output that was not regenerated.
