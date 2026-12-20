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

Apply the [communication guidelines](../../reference/communication-guidelines.md) to replies to the user, including review findings and recommendations. Preserve the required report format, severity levels, confidence ratings, and evidence requirements. Use the applicable documentation standards when evaluating documentation or proposing replacement text.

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

Read the documentation map in `AGENTS.md` and review every affected surface, including Markdown, YAML, snippets, skill files, and other files that are not MDX. Do not paste the map into the report. Consult additional sources only as needed to verify affected claims, metadata, or link destinations.

`lifecycle_status: review` is required only for an applicable authored MDX page under `fern/docs/pages/` that uses that field. A missing lifecycle status on any other surface is not a finding.

Read the guides that apply to the changed material: `doc-infrastructure/technical-accuracy-rules.md`, `doc-infrastructure/style-guide.md`, `doc-infrastructure/terminology.md`, `doc-infrastructure/fern-platform-rules.md`, `doc-infrastructure/content-model.yml`, and the relevant template. Compare coverage with the approved scope. Check glossary wording, terminology, and accepted vocabulary where those surfaces changed. Follow the Generated files section of `AGENTS.md` when a generated output is part of the change.

For each checkable claim, compare it with the implementation, configuration, tests, or other source of truth. Cite a line that contains the identifier or sentence you name. Separate a factual mismatch from an editorial judgment. If a claim cannot be verified, record the question. Do not fill the gap with an assumed detail.

### Review page metadata and relationships

Independently check every applicable field on every affected authored page, even
when the change leaves the frontmatter or page scope untouched. Read the whole
page and use the content model and applicable template. A valid page ID alone
doesn't establish that the destination serves the reader's intended task.

- Check the ID for stability and uniqueness. Compare the title, subtitle,
  description, content type, and audience with the page's purpose and content.
- Check topics, components, related terms, and type-specific fields such as
  tags, dataset version, and API version against substantive coverage and
  source evidence. Flag missing required fields, obsolete values, and optional
  omissions that materially hinder navigation or discovery.
- Compare prerequisites, next steps, and related pages with the approved
  structure, visible sections, relevant inline links, and destination pages.
  Check whether the reader needs each page first, would logically continue
  there, or would use it for context. Check for missing, misplaced, obsolete,
  or misleading relationships. Flag destinations repeated in related reading
  and elsewhere on the page, even when links use different anchors. Compare
  registered IDs in `related_pages` with the published destinations under
  **Related pages**. Report mismatches and empty fields or sections. Both
  should be absent when no complementary reading qualifies. Preserve valid
  prerequisite and next-step relationships.
- Check lifecycle status and generated date freshness where applicable.
  Respect the read-only boundary and the rule against repeating validation failures.

Report both new and pre-existing discrepancies. Use the comparison evidence
to distinguish them and mark the origin unknown when you can't tell. Cite the
field, conflicting passage or destination, and applicable content model rule.
Identify corrections outside the approved scope separately. Report coverage
even if you find no discrepancies.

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
   Evidence: documentation `<path>:<line>` and supporting source locations, content model rule, or validation result.
   Recommendation: <correction>.

### Coverage

- <approved item not covered, or none>
- Metadata and relationships checked for <pages or groups, or not applicable>.
- <fields, pages, or destinations left unchecked and why, or none>

### Unresolved accuracy

- <question that could not be verified, or none>

### Validation consulted

- <command and result supplied by the author, or not supplied>
```
