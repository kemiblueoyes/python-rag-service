---
name: wf-docs-review
description: >
  Review Python RAG Service documentation changes against the approved scope
  and current implementation. Use for an independent read-only review of
  affected documentation surfaces, including files that are not MDX. Reports
  findings and does not edit or approve the documentation.
---

# Documentation review

Review documentation changes independently. Report findings with evidence. Do not edit the files.

## Responsibility

Check technical claims, coverage, editorial quality, and consistency against the approved scope and the current implementation.

## Inputs

- The documentation changes.
- The approved scope.
- Implementation evidence.
- Validation results the author already produced, when available.

## Outputs

A review report. Do not change files.

## Boundaries

- Do not edit documentation, skills, generated outputs, or implementation files.
- Do not set `lifecycle_status`, including `published`.
- Do not approve the documentation, create a pull request, or merge.
- Do not start another documentation stage.
- Do not restate a failure that the supplied validation output already reports. Do not treat a passing validator as proof that a claim is true.

## Procedure

Read the documentation map in `AGENTS.md` and review every affected surface, including Markdown, YAML, snippets, skill files, and other files that are not MDX. Do not paste the map into the report. Search an additional location only when an affected claim depends on it.

`lifecycle_status: review` is required only for an applicable authored MDX page under `fern/docs/pages/` that uses that field. A missing lifecycle status on any other surface is not a finding.

Read the guides that apply to the changed material: `doc-infrastructure/technical-accuracy-rules.md`, `doc-infrastructure/style-guide.md`, `doc-infrastructure/terminology.md`, `doc-infrastructure/fern-platform-rules.md`, `doc-infrastructure/content-model.yml`, and the relevant template. Compare coverage with the approved scope. Check glossary wording, terminology, and accepted vocabulary where those surfaces changed. Follow the Generated files section of `AGENTS.md` when a generated output is part of the change.

For each checkable claim, compare it with the implementation, configuration, tests, or other source of truth. Cite a line that contains the identifier or sentence you name. Separate a factual mismatch from an editorial judgment. If a claim cannot be verified, record the question. Do not fill the gap with an assumed detail.

## Severity and confidence

Judge severity by reader impact. Do not assign it from the finding type.

- **P0:** A reader who follows the documentation could cause an outage, data loss, security exposure, credential mishandling, or a broken deploy.
- **P1:** The problem blocks setup, release, API integration, migration, or a common task.
- **P2:** The documentation is likely to mislead a reader.
- **P3:** Lower-risk cleanup or polish.

State confidence separately as **confirmed**, **likely**, or **unverified**.

## Report

```markdown
**Documentation review: <scope>**

Read-only. No files were edited.

### Findings

1. **<severity> — <title>.** Confidence: <confirmed | likely | unverified>.
   Claim or gap: <what the documentation says or omits>.
   Evidence: documentation `<path>:<line>`; implementation `<path>:<line>` or validation result.
   Recommendation: <correction>.

### Coverage

- <approved item not covered, or none>

### Unresolved accuracy

- <question that could not be verified, or none>

### Validation consulted

- <command and result supplied by the author, or not supplied>
```
