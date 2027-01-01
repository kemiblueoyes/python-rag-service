# Maintain the documentation

Use this guide to choose a documentation workflow, find the project standards,
and prepare changes for review and publication. Run commands from the repository
root. Links in this README are relative to `doc-infrastructure/`.

## Choose a workflow

| What you need to do | Start here |
| --- | --- |
| Create a guide, tutorial, explanation, or reference page | [Create a page](#create-a-page) |
| Correct or extend an existing page | [Update an existing page](#update-an-existing-page) |
| Decide where to record a change | [Add a changelog entry](#add-a-changelog-entry) |
| Define a term or review glossary coverage for a feature | [Update terminology and the glossary](#update-terminology-and-the-glossary) |
| Check documentation after a code or configuration change | [Review drift](#review-drift-docs-sync-audit) |
| Refresh generated documentation | [Regenerate derived files](#regenerate-derived-files) |
| Preview diagrams and pages | [Preview the site](#preview-the-site) |
| Check publication readiness | [Validate changes](#validate-changes), then [Publish and verify](#publish-and-verify) |

## Find the standards and sources

Use the documentation map in [AGENTS.md](../AGENTS.md) to locate implementation
and tests for the behavior being documented. Existing prose provides context;
verify behavior claims against the relevant implementation or recorded evidence.

### Writing and page design

- [Content model](content-model.yml): content types, required metadata,
  controlled vocabularies, and guidance for selecting page relationships.
- [Style guide](style-guide.md): structure, voice, readability, cross-references,
  acronyms, diagrams, and editorial review.
- [Technical accuracy rules](technical-accuracy-rules.md): verification of
  behavior, examples, configuration, limitations, and evaluation results.
- [Terminology](terminology.md): preferred names and distinctions between
  concepts, including operations and automation.
- [Fern platform rules](fern-platform-rules.md): MDX, links, components, and
  navigation conventions.
- [Templates](templates/): content-type structures used when authoring pages.
  The files in [test-templates](templates/test-templates/) are validator fixtures,
  not alternative authoring templates or published pages.

### Content and configuration

| Location | Purpose |
| --- | --- |
| [Page sources](../fern/docs/pages/) | Authored MDX, changelog entries, and the generated glossary |
| [Site configuration](../fern/docs.yml) | Navigation, URLs, tabs, branding, and publishing instance |
| [Shared snippets](../fern/docs/snippets/) | Reusable content included by pages |
| [Page registry](page-registry.yml) | Generated page IDs and content types for metadata relationships |
| [Glossary source](../docs/data/glossary.yml) | Definitions, examples, aliases, and related terms |
| [OpenAPI specification](../fern/openapi.yml) | Generated API contract used by Fern |
| [Vale styles](../styles/) and [configuration](../.vale.ini) | Automated prose and terminology checks |
| [Mermaid palette](diagram-styles/mermaid-theme.json) | Shared flowchart class colors |
| [Site CSS](../fern/styles.css) | Site presentation, including Mermaid styling |
| [Documentation commands](../src/rag_service/commands/documentation/) | Page initialization, metadata, registry generation, and validation |

## Work with an agent

The repository skills live in [.agents/skills](../.agents/skills/). Their
`SKILL.md` files define the current workflow and approval checkpoints. The
commands and source ownership described here apply whether you work manually
or with an agent.

### Create new pages: author-doc-page

Use [author-doc-page](../.agents/skills/author-doc-page/SKILL.md) for a new page,
including a page already initialized with frontmatter only. It does not apply
to updates to existing authored documentation.

The skill proceeds through outline, draft, final draft, and metadata and
relationship finalization. It requests approval at the checkpoints defined in
the skill. Pages remain `draft` through final-draft review, then move to `review`;
final approval moves them to `published` and triggers production validation.
It also requests approval before changing relationships on other pages.

### Review drift: docs-sync-audit

Use [docs-sync-audit](../.agents/skills/docs-sync-audit/SKILL.md) to compare docs
with a feature, PR, branch, release, API, configuration, command, or repository
area. It reports evidence from both documentation and implementation and states
coverage limits. The audit is read-only unless updates are requested.

### Maintain definitions: update-glossary

Use [update-glossary](../.agents/skills/update-glossary/SKILL.md) for named terms
or a feature area that may need glossary additions or revisions. It reviews
terminology, existing definitions, documentation, and relevant implementation;
then presents proposed YAML entries and terminology issues together for review.
It applies only approved entries and runs the glossary generator and checks.

### Document releases: add-changelog-entry

Use [add-changelog-entry](../.agents/skills/add-changelog-entry/SKILL.md) to
assess changes from pull requests, commits, diffs, or supplied context. The
skill verifies claims, drafts qualifying release notes, and asks for approval
before marking new entries as published. It flags internal publishing changes
for you to record separately and leaves the internal changelog unchanged.

### Agentic documentation workflow

These skills support the documentation workflow for a merged product pull
request. Each one states its own inputs, outputs, and stopping point. They are
separate from the manual skills above.

- [wf-docs-impact](../.agents/skills/wf-docs-impact/SKILL.md) reports whether
  documentation or a release note is needed. It does not edit files.
- [wf-release-note](../.agents/skills/wf-release-note/SKILL.md) drafts one
  release note, or records that no note is needed.
- [wf-docs-scaffold](../.agents/skills/wf-docs-scaffold/SKILL.md) creates stubs
  and navigation for approved new pages, then stops.
- [wf-docs-author](../.agents/skills/wf-docs-author/SKILL.md) updates existing
  documentation, outlines a stub, or drafts a page. It reassesses metadata
  before handoff. Run one mode at a time.
- [wf-docs-review](../.agents/skills/wf-docs-review/SKILL.md) reviews the
  affected documentation, including files that are not MDX pages. It
  independently checks all applicable page metadata and reports findings
  and coverage without editing files.

Provenance for the workflow skills is recorded in
[ATTRIBUTIONS.md](agentic-workflow/ATTRIBUTIONS.md).

#### Validate a structured documentation impact assessment

Ask `wf-docs-impact` for a manual audit or a PR assessment to get Markdown
by default. To get JSON, explicitly request **automated output** for a merged
PR and supply the complete intake evidence and assessment checkout. The skill
returns its conclusions in the response. It stays read-only.

The [Pydantic models](../scripts/docs_impact_models.py) define two version 1
schemas. The [validation utility](../scripts/docs_impact.py) keeps their
responsibilities separate.

| Data | Supplied by |
| --- | --- |
| [Agent conclusions](agentic-workflow/wf-docs-impact.agent.v1.schema.json) | The agent supplies classification, the release note recommendation, findings, changes with no documentation impact, coverage and checks. |
| [Complete assessment](agentic-workflow/wf-docs-impact.v1.schema.json) | The utility adds `schema_version` and `scope`. The PR number, URL, target branch, merge revision, comparison range and file count come from intake. Git supplies the assessment checkout path, revision and local changes. |

See the [simulated assessment for PR #8](../tests/fixtures/docs-impact-pr-8.simulated.json).
It uses real PR metadata and sample conclusions, inspection records and
checkout details. Run this command from the repository root to check the example.

```bash
uv run python -m scripts.docs_impact validate tests/fixtures/docs-impact-pr-8.simulated.json
```

For a real assessment, use `docs-intake.json` from a successful, eligible
intake run. Save the agent response as `conclusions.json` outside the
checkout. In this example, `work` names the directory containing both files
and `checkout` names the repository the agent actually inspected. Replace
the example paths. Keep that checkout unchanged through assembly and verification.

```bash
work=/path/to/artifacts
checkout=/path/to/assessed-repository
uv run python -m scripts.docs_impact assemble "$work/conclusions.json" \
  --intake "$work/docs-intake.json" --checkout "$checkout" > "$work/assessment.json"
uv run python -m scripts.docs_impact validate "$work/assessment.json" \
  --intake "$work/docs-intake.json" --checkout "$checkout"
```

Assembly writes the complete assessment to standard output. Validation prints
`Valid assessment` on success. Both commands exit with a nonzero status on
failure. Correct the reported field before using the assessment. Without
`--intake` or `--checkout`, validation skips the corresponding external
comparison. It checks the structure and internal consistency of an archived
assessment. It cannot establish that a cited passage supports a conclusion.

Use the intake artifact from a trusted run. The utility checks its completion
status and scope, and relies on intake for patch verification. Git reports
local modifications as porcelain status lines, including untracked files.
An empty array means the assessment checkout was clean. The intake collector's
temporary checkout may differ from the one used for assessment.

Keep the assessment unchanged during review. Refer to a finding by its ID
within that assessment and to the release note recommendation by
`release_note`. Store any later decisions separately.

For structured generation, use the agent schema. Every object requires its
declared fields and rejects extra keys. Nullable fields still require a key.
Check support for patterns, array limits and numeric bounds with the chosen
model. JSON Schema alone cannot check all Pydantic rules, such as finding ID
uniqueness and the relationship between evidence and scope. Run the local
validator even when the response matches the schema. The automated job uses these same Python models and assembly functions.

After changing the models, regenerate both schemas and check for drift.

```bash
uv run python -m scripts.docs_impact schema
uv run python -m scripts.docs_impact schema --check
```

#### Run the automated impact assessment

[Documentation intake](../.github/workflows/docs-intake.yml) still collects
evidence for eligible merges into `dev` and manual replays. The impact job
requires successful collection and `ready == 'true'`. It inherits the
collector's effective dry run flag, including forced dry runs outside `dev`.
**A dry run still costs money when Codex runs.** The assessment stays
read-only. The [Issue job](#manage-documentation-issues) can publish validated
results on live runs. A saved assessment can bypass Codex entirely.

1. Download the evidence artifact by the name emitted by this run's evidence
   job. Verify its SHA-256, completion, scope, event, PR and effective dry run.
2. Check out the trusted workflow SHA under `trusted`. Use its locked
   `docs-impact` dependencies, instructions, schema pair and validation code.
   The collector's checkout helper creates a separate clean `product` clone
   at the original merge. The [prompt](agentic-workflow/impact-prompt.md)
   treats historical content as untrusted evidence. Never install or run the
   product under assessment. Only use workflow revisions that have been
   reviewed, including changes to scripts, dependencies and agent configuration.
3. [Preflight](../scripts/docs_impact_run.py) checks for schema drift,
   verifies the historical checkout and, when AI is enabled, checks the
   execution branch, model and presence of the environment key.
4. One [Codex Action v1.16](https://github.com/openai/codex-action/tree/72a8252ca7bc8723ad872daa57b92783c378dc11)
   invocation uses the agent schema, configurable reasoning effort, CLI and Responses
   proxy 0.177.3, an isolated Codex home, `:read-only` permissions and
   `drop-sudo` on a disposable Ubuntu runner. The action has 20 minutes
   inside a 35-minute job. Its default actor check requires repository write
   access for the triggering user. The job token only needs contents read.
   Intake also requires pull requests read. Checkout credentials are not persisted.
5. The adapter rechecks the evidence and checkout. It validates the original
   conclusions with Draft 2020-12 JSON Schema and Pydantic, calls the existing
   assembler, checks the complete schema, Pydantic model and scope, and
   compares every agent field before exposing `assessment.json`. The
   [summary renderer](../scripts/docs_impact_summary.py) uses the validated
   object directly. A successful `Not needed` includes reasons.
   The Issue job checks for a discrepancy with an earlier assessment.

The workflow pins checkout v7.0.1, setup-python v6.3.0, setup-uv v7.6.0,
upload-artifact v7.0.2, download-artifact v8.0.2 and Codex Action v1.16
by commit. Verify tags and review source before changing the pins.

##### Configure AI execution

Keep the workflow on the default branch so GitHub offers manual dispatch.
Select `test/docs-workflow` or `dev` to run the assessment. Dispatching from
`main` runs intake only. Put the reviewed workflow and supporting files on
`dev` for automatic assessments. Protect both trusted branches.

Configure the GitHub environment `docs-impact` to allow only `dev` and
`test/docs-workflow` as deployment branches. The environment applies to the
whole impact job, including disabled preflight. For unattended merges, use
an environment without a required reviewer. Allow the pinned actions and
their dependencies, including setup-node.

| GitHub setting | Value |
| --- | --- |
| Environment secret `DOCS_OPENAI_API_KEY` | Dedicated OpenAI project key with Responses API access and access to the selected model |
| Repository variable `DOCS_IMPACT_ENABLED` | Only `true` enables paid Codex execution. Defaults to `false`. |
| Repository variable `DOCS_ISSUE_ENABLED` | Only `true` allows Issue creation, history comments and updates outside dry runs. Defaults to `false`. |
| Repository variable `DOCS_IMPACT_MODEL` | Optional. Defaults to `gpt-5.4-mini`. Also accepts `gpt-5.4` and `gpt-6.3-astra`. |
| Repository variable `DOCS_IMPACT_EFFORT` | Optional. Defaults to `medium` when unset or empty. Choose a reasoning effort supported by the selected model. |

##### First hosted test

1. After review, make the workflow available on the default branch and the
   reviewed implementation on `test/docs-workflow`. Update the workflow on
   both branches so the form and selected run support the same inputs.
   Keep AI disabled.
2. Open **Actions → Documentation intake → Run workflow**. Select
   `test/docs-workflow`, enter PR `8` and leave `dry_run` checked.
   Optionally enter **Test notes** to describe the comparison. Notes appear
   as plain text in the intake summary and in `execution.json`. Keep secrets
   out of notes. The workflow excludes notes from the evidence and prompt.
   Confirm the summary reports merge `13c6382` and a disabled assessment.
3. For the paid test, configure the environment secret and initial model
   above. Set `DOCS_IMPACT_ENABLED=true` last. This enables both manual
   assessments and eligible automatic runs on branches with the new workflow.
4. Repeat the dispatch. **Dry runs can incur API charges.** Confirm the
   summary shows the original merge, effective dry run, classification,
   validation results and execution details. Download the
   `docs-intake-<run_id>-<attempt>` and `docs-impact-<run_id>-<attempt>`
   artifacts. Compare the assessment with the independent PR 8 assessment.
5. To repeat, dispatch the same PR again with the same settings. Each
   execution can incur a separate charge. No variable changes are needed.

##### Automatic functional test

With the reviewed workflow on `dev` and AI enabled, observe the next eligible
product PR merge into `dev`. Confirm the closed PR event starts evidence
collection and the impact job runs when intake is ready. Check the PR number,
merge SHA, effective dry run (`false`), summary and artifacts. An excluded PR
should skip assessment. No per-merge configuration is needed.

Set `DOCS_IMPACT_ENABLED=false` to stop future AI calls. Cancel queued or
running jobs separately if needed. Evidence collection remains available.

##### Costs and retry policy

**$10 per month is a monitoring target.** The workflow has no spending limit
and continues assessing eligible PRs if spending exceeds the target. Review
monthly project charges in the OpenAI dashboard separately. Use each run's
summary and `execution.json` to identify the PR, workflow run ID, attempt,
skill, model, duration, token counts and estimated cost. Include replays
and failed runs when reviewing charges.

The [action manifest](https://github.com/openai/codex-action/blob/72a8252ca7bc8723ad872daa57b92783c378dc11/action.yml)
exposes the final message, with no billing counter. The adapter reads the last
cumulative token count when a single [CLI session](https://github.com/openai/codex/blob/rust-v0.177.3/codex-rs/rollout/src/policy.rs)
provides one. Raw sessions are never uploaded. Missing or ambiguous telemetry
produces nulls. Counts can be partial on failure. Confirm usage with the
project's billing dashboard, including unsuccessful runs.

At [GPT-5.4 mini standard rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini),
100,000 uncached input and 10,000 output tokens would cost about **$0.12**.
This is an illustration, not a measured PR 8 run. The estimate separates cached
input from ordinary input and counts output once. It excludes tool fees,
tier adjustments and other charges. Only one model runs. The alternate
[gpt-5.4](https://developers.openai.com/api/docs/models/gpt-5.4) costs more.
Recheck the price table before changing models.

To try Astra, set `DOCS_IMPACT_MODEL` to `gpt-6.3-astra`. Keep
`DOCS_IMPACT_EFFORT=medium` or select another supported level. The
[pinned Action](https://github.com/openai/codex-action/blob/72a8252ca7bc8723ad872daa57b92783c378dc11/src/runCodexExec.ts)
forwards both settings and the output schema. [Codex CLI 0.177.3](https://github.com/openai/codex/releases/tag/rust-v0.177.3)
includes Astra in its model catalog. In local tests at medium and high
effort, the CLI sent the selected model, effort and assessment schema to
a mock endpoint through the matching Responses proxy. The CLI reported
258,400 usable context tokens for Astra. Both GPT-5.4 models also forwarded
correctly at medium effort, with a warning about fallback model metadata.
Neither GPT-5.4 model appears in the bundled catalog of either CLI 0.172.0
or 0.177.3. A live run is still needed to confirm project access and API
acceptance.

[Astra Standard prices](https://developers.openai.com/api/docs/models/gpt-6.3-astra)
in USD per million tokens apply to each request in full.

| Input tokens per request | Ordinary input | Cached reads | 30-minute writes | 12-hour writes | Output |
| --- | ---: | ---: | ---: | ---: | ---: |
| Up to 272,000 | $8 | $0.40 | $10 | $20 | $40 |
| Above 272,000 | $16 | $0.80 | $20 | $40 | $60 |

The estimator subtracts reads and writes from total input before charging
each category once. CLI session logs include write counts but omit the
[cache lifetime](https://developers.openai.com/api/docs/guides/prompt-caching).
Estimates assume the default 30 minutes. Each million 12-hour writes would
add $10 for short requests or $20 for long requests. If request counts or
write counts cannot be reconciled with session totals, the workflow shows
available usage and leaves the Astra cost unavailable. Check
`usage_warning` in `execution.json` for the pricing assumption or diagnostic.

There are **zero automatic workflow retries**. The action cannot reliably
distinguish temporary failures from invalid schemas or already billed requests.
Linux drop-sudo also prevents a second protected invocation in the same job.
Internal client transport retries are outside the workflow's retry count.
After a transient failure, you can dispatch the same PR again.

##### Results and troubleshooting

Actions lists the PR number with the configured model and reasoning effort
or **AI disabled**. Check the summary to see whether the assessment ran.

- `execution.json` records the PR, run, attempt, workflow revision, skill,
  model, reasoning effort, test notes, dry run, action duration, retry count,
  available token totals and estimated USD. Setup failures before Python
  starts can produce only a minimal diagnostic. Forced runner termination can prevent artifact upload.
- `conclusions.json` is the original output when present, even if invalid.
  Treat it as untrusted. Only use `assessment.json` from a successful job
  with status `validated`. Artifacts and action logs can contain repository
  text. Restrict access accordingly.
- Missing evidence, inconsistent metadata or a dirty checkout require fresh
  intake and a clean clone. Check the selected ref and full Git history.
- If assessment is skipped, check the selected branch and intake result.
  For a missing key, verify the environment and secret name. For an action
  failure inspect actor permissions, proxy startup, model access, timeout
  and structured output support. A schema rejection requires reviewing the
  provider's supported subset and the generated model before another run.
- Missing, malformed or contradictory conclusions fail the job. Inspect
  the raw file and validation stage. A failed assessment gives no decision.
  Use the commands above to check assembly locally. For offline tests run
  `uv run pytest tests/scripts` and `actionlint .github/workflows/docs-intake.yml`.

#### Manage documentation Issues

The separate [Issue job](../.github/workflows/docs-intake.yml) uses the
validated assessment. It makes no model calls. Writers can discuss the
recommendations in Issue comments. The separate [review workflow](#review-a-documentation-assessment) records
human decisions. Neither job drafts documentation or release notes.

##### Set up GitHub

- Enable Issues and keep the existing `documentation` label. No additional
  labels, tokens or billing credentials are needed. Filter the backlog with
  `is:issue is:open label:documentation "[Documentation]" in:title`.
- Allow the Issue job to read contents and Actions artifacts and to write
  Issues using `GITHUB_TOKEN`. Only that job requests `issues: write`.
  It runs outside the AI environment. Evidence collection and assessment
  keep their read-only permissions. The runner provides the GitHub CLI.
- Protect the trusted branches and review workflow changes before deployment.
  Make the new manual input available on the default branch and deploy the
  full implementation on the selected trusted branch.

The two repository variables work independently. Only the exact value
`true` enables each setting. A validated replay skips Codex in every row.

| `DOCS_IMPACT_ENABLED` | `DOCS_ISSUE_ENABLED` | Fresh eligible PR | Validated replay |
| --- | --- | --- | --- |
| `false` | `false` | Evidence only | Preview |
| `false` | `true` | Evidence only | Can write Issues |
| `true` | `false` | Paid assessment and preview | Preview |
| `true` | `true` | Paid assessment and possible Issue writes | Can write Issues |

An effective dry run always prevents Issue writes, including history comments.
It still allows a preview when a validated assessment is available. When
Issue writes are disabled, even a live request produces a preview. The
original intake dry-run value remains unchanged for evidence verification.
Set `DOCS_ISSUE_ENABLED=false` to stop future Issue writes independently
of AI execution. Check queued and running jobs separately.

##### Read and maintain an Issue

The title uses the verified PR number and title. The introduction links to
the PR and merge commit. Findings keep their IDs and appear in severity
order. **What changed** highlights one or two sentences about the new
behavior. The renderer uses the finding’s description of the change, then
a short evidence statement or the PR title if needed. The documentation
gap, reader impact and recommended updates stay visible.
Expand supporting evidence to check implementation and documentation lines
at the merge. Missing or unverified locations appear as text. The release
note recommendation stands alone. Expand the coverage and checks to see
limitations. Assessment details identify the source run, schema, UTC date
and SHA-256 of the exact assessment bytes.

| Result | Action |
| --- | --- |
| Needed, potentially needed or release note only | Create an Issue or update the existing open assessment. |
| Equivalent result | Leave the Issue unchanged. |
| Not needed | Report in the summary. Flag an existing Issue for review. |
| Closed Issue | Flag it for review and leave it closed. |
| Excluded PR, failed validation or disabled assessment | No new assessment enters Issue management. |
| Effective dry run | Report the intended action and save the Markdown preview without writing Issues or comments. |

The job serializes runs by PR number and lists open and closed Issues across
all pages. It checks the repository and PR marker, GitHub Actions bot identity
and body checksum. A recognizable title can block creation if a marker goes
missing. A title alone cannot authorize an update. Keep the hidden markers
and use comments for discussion. If both title and identity markers are
removed, GitHub has no independent PR-to-Issue registry for recovery.

The comparison hash uses validated assessment values, excluding the checkout
path. JSON indentation, object key order, renderer changes, run IDs and
execution times do not trigger updates. Wording and list order can affect
the comparison. Always use the exact digest for future approval integrity.

Before replacing the body, the workflow copies the full previous assessment
to a comment and reads the Issue again. It leaves titles, labels, state and
human comments alone. GitHub does not combine the archive and update in one
transaction. Avoid editing the body during an update. A change between the
last read and write can still race the workflow. GitHub concurrency may
replace a pending run when multiple runs queue for one PR.

##### Preview a saved assessment locally

Run from the repository root with the merge commit available in Git.
Supply the original PR title. Omit `--execution` if the report is unavailable.
The local command validates the assessment and renders Markdown only.
It cannot authenticate the artifact, inspect live duplicates or publish.

```bash
dir="$HOME/Downloads/docs-impact-52421304463-1"
uv run python -m scripts.docs_issue preview "$dir/assessment.json" \
  --execution "$dir/execution.json" \
  --title 'Make evaluation depth configurable across baseline and experiment com…' \
  --output /tmp/issue-preview.md
```

##### Test on GitHub without another model call

1. Leave `DOCS_IMPACT_ENABLED=false` throughout this test. Start with
   `DOCS_ISSUE_ENABLED=false`. Open **Actions → Documentation intake → Run
   workflow**. Select `test/docs-workflow`, PR `8`, and leave **Dry run** checked.
2. Enter `52421304463` in **Reuse a validated manual run ID** while the
   original Astra artifact remains available. Verify the field is present
   and populated before dispatch. A blank field takes the normal path and
   can incur charges even during a dry run.
3. Confirm evidence collection succeeded, the impact job was skipped and
   the Issue summary shows the proposed action. Download
   `docs-issue-<run_id>-<attempt>` and inspect `issue-preview.md`.
4. After review, to test live creation, keep the original source ID,
   set `DOCS_ISSUE_ENABLED=true`, clear **Dry run** and dispatch again.
   Keep paid execution disabled. Only PRs merged
   into `dev` can leave dry-run mode. Inspect the Issue and its label.
5. Repeat with the same source ID to confirm an unchanged Issue. To test
   reassessment, preview a different validated source for the same PR
   before running it live. Check the previous assessment comment and
   retained discussion. A replay can deliberately restore older conclusions.

Each replay collects current PR metadata and checks the original merge
again. Reuse requires a completed, successful manual intake run in this
repository on the same trusted branch. Its commit must be an ancestor of
the selected revision. The latest attempt must contain the original
`docs-impact-<run_id>-<attempt>` archive. Use the assessment run ID,
not the Issue replay ID. The job verifies the archive digest, run identity,
execution status, PR, revision, intake scope, schemas, Pydantic models
and matching conclusions. A failed replay never falls back to Codex.

##### Recover from a stopped Issue job

- Check the summary for a conflict, changed body or duplicate. Compare the
  original artifact with the Issue history, preserve human edits separately
  and resolve the conflict manually before replaying.
- For permission failures, check Actions policy and the repository label.
  After a timeout or partial update, check for an existing Issue or archive
  comment first. A replay reuses an identical archive comment.
- If an artifact expired, use a different trusted source or preview a
  saved local copy. Local files cannot authorize a live operation.
- The archive limit is 16 MiB compressed and expanded. An Issue body or
  archive comment over 65,536 characters blocks publication. Review the
  complete preview artifact and handle the oversized assessment manually.
- Run `uv run pytest tests/scripts/test_docs_issue.py` for simulated REST
  responses and `actionlint .github/workflows/docs-intake.yml` for workflow
  checks. Keep downloaded assessments outside the repository.

#### Review a documentation assessment

Use [Documentation review](../.github/workflows/docs-review.yml) on the
default branch. This workflow reads the assessment on an open, verified
Issue. It never calls Codex, edits the Issue body or generates content.

##### Configure review

| Repository variable | Purpose |
| --- | --- |
| `DOCS_REVIEW_ENABLED` | Set to exactly `true` to process comments and write review status. Defaults to disabled. Manual previews work while disabled. |
| `DOCS_REVIEW_SHA` | Required full 40-character SHA of a reviewed commit containing the scripts and locked dependencies. Pin the reviewed implementation from `test/docs-workflow` during testing. |
| `DOCS_REVIEWER_IDS` | Optional comma-separated numeric GitHub user IDs, for example `1234,5678`. The personal repository owner is already authorized, including on their own PRs. |

Protect the default branch, the implementation and access to repository
variables. Install the workflow on the default branch for comment events
and manual dispatch. Deploy the intake changes and review code together
on each trusted intake branch. Keep the pin aligned with the intake
implementation. Never take a checkout ref from Issue text.

The identification job reads Issues. The review job uses `GITHUB_TOKEN`
with contents read and Issues write. It accepts only human user accounts
and ignores PR conversations, bot commands and ordinary discussion.
Issue and review jobs serialize by product PR. Each run scans all comment
pages in ID order so a replaced pending run can be reconciled later.

The review switch works independently of paid assessment and live Issue
management. Disabling review blocks downstream verification. Before
re-enabling, preview outstanding comments. Reconciliation can pick up
commands submitted while processing was off. With existing approvals,
intake must suspend review before replacing the assessment. If review is
disabled, enable it and replay intake to finish that change safely.

##### Submit a decision

Copy the version from the status comment. This example uses Issue #9's
original PR #8 assessment. Replace the version if the comment differs.

```text
/docs-review 8be66865e3b1-r1
F001 approve
F002 reject — Already addressed in another PR
F003 defer — Waiting for product confirmation
release-note approve
```

Use one line per item. A rejection or deferral can include a reason of
up to 500 characters after a spaced em dash. A malformed line, repeated
item, unknown ID or wrong version rejects the entire comment. Check
**Commands requiring correction** and submit a new comment. An approval
for a release note requires a recommendation of `needed`.

Submit only the items you want to change. Other decisions stay in effect.
For example, to revise F003, post a new comment.

```text
/docs-review 8be66865e3b1-r1
F003 approve
```

Editing or deleting a command invalidates its active decisions. Removing
reviewer access has the same effect on reconciliation. Earlier approvals
do not take their place. An identical repeat adds no new decision.

##### Recover and verify decisions

One bot comment shows the current table, up to eight recent decisions and
five recent command errors. The hidden record preserves all accepted
decisions, reasons, invalidations, assessment cycles and command feedback.
If needed, the workflow writes additional checksum-verified history blocks
before updating that comment. Missing blocks, multiple status comments or
a damaged record block verification. If the visible table alone cannot fit,
the workflow stops before replacing the record. Comments are mutable.
Checksums detect corruption but do not protect against privileged tampering.

Only the active assessment digest and review cycle apply. Equivalent
intake replays keep the current Issue and decisions. A changed assessment
suspends approval before replacement. Each replacement starts a new cycle,
including a return to an older digest. A change to `Not needed` suspends
existing review. Closed Issues cannot authorize work. If reassessment is
interrupted, inspect the body and replay the intended validated assessment
through intake. If a status was lost, inspect history before deliberately
initializing a fresh pending review. Deleted history cannot be reconstructed
from a missing snapshot once backups expire.

A manual reconciliation rebuilds `approval.json` from persistent comments
after artifact expiration. Preview runs produce `preview.json` only.
Retain the original assessment file separately. Future execution must call
`scripts.docs_review.authorize` for each item with the exact assessment,
the validated record, trusted Issue and PR numbers, current configuration
and GitHub access. It checks live comments and reviewer authorization again.
Only a current approved item passes. A missing file, stale decision,
unverified command or API failure must stop execution. The release-note
simulator is separate and cannot authorize real work. No environment
approval or downstream execution is configured here.

##### Functional test with Issue #9 after deployment

1. Keep `DOCS_IMPACT_ENABLED=false` and `DOCS_ISSUE_ENABLED=false`.
   Set the reviewed SHA. Keep review disabled initially.
2. On the default branch, run **Documentation review** for Issue `9`
   with **Initialize** and **Preview only** checked. Inspect `status.md`
   and `preview.json`. Check the PR, three titles and release note.
3. After authorization for live testing, enable review and repeat with
   **Preview only** cleared. Confirm a single pending status comment.
4. Submit a partial review using the displayed version. Try an unknown ID
   and verify the correction message. Submit the complete example, then
   revise one item. Inspect the same status comment and `approval.json`.
5. On disposable test commands only, edit or delete an active decision.
   Verify pending status without reinstating a previous approval. Run
   reconciliation again and confirm it does not duplicate decisions.
6. For reassessment testing, separately enable Issue writes and replay
   the same saved assessment, then a different validated assessment and
   finally the original. Use intake on the trusted source branch with a
   source run ID. Check unchanged decisions on the first replay and fresh
   pending cycles on both replacements. Keep AI disabled throughout.
7. Disable review when finished. No step generates documentation.

#### Validate a structured release note

Ask `wf-release-note` to draft a note from an approved assessment for the
usual manual workflow. It edits the dated page, runs the documentation
checks and summarizes the result. Ask explicitly for **automated JSON output**
to receive proposed MDX without editing the checkout. Provide the assessment,
implementation evidence, release date, destination context and separate
decision on the release note recommendation.

The [models](../scripts/release_note_models.py) define two version 1 schemas.
The [utility](../scripts/release_note.py) reads JSON and the destination
checkout. Only its schema generation command writes repository files.

- The [agent schema](agentic-workflow/wf-release-note.agent.v1.schema.json)
  carries the outcome, justification, full MDX string, implementation and
  documentation references, unresolved placeholders, questions and limitations.
  For a draft, cite the implementation at the merged revision. Record each
  template See placeholder by its line in the decoded MDX and intended target.
  Use `needs_clarification` for blockers and `not_needed` for ineligible changes.
  Both carry null content and produce operation `none` with no destination.
- The [complete schema](agentic-workflow/wf-release-note.v1.schema.json)
  adds the schema version, PR scope from the assessment, the assessment schema
  version and SHA-256 of its exact file bytes, release date, destination and
  operation. Keep the assessment file unchanged, including whitespace.
  Supply `--intake "$work/docs-intake.json"` to both commands to compare
  the PR and revision with trusted intake. Without it, the assessment supplies
  the verified scope. The destination checkout can differ from the merge.

Try the simulated PR #8 [agent proposal](../tests/fixtures/release-note-pr-8.agent.simulated.json)
and [complete example](../tests/fixtures/release-note-pr-8.simulated.json).
The [decision](../tests/fixtures/release-note-pr-8.decision.simulated.json),
assessment conclusions, date and prose are simulated. The cited PR paths
and revision identify the evidence to inspect. These files do not establish
a human decision or deployment.

```bash
work=$(mktemp -d)
example=tests/fixtures/release-note-pr-8
inputs=(--assessment tests/fixtures/docs-impact-pr-8.simulated.json
        --simulated-decision "$example.decision.simulated.json"
        --release-date 2026-12-27 --checkout .)
uv run python -m scripts.release_note validate-agent "$example.agent.simulated.json"
uv run python -m scripts.release_note assemble "$example.agent.simulated.json" \
  "${inputs[@]}" > "$work/release-note.json"
uv run python -m scripts.release_note validate "$work/release-note.json" "${inputs[@]}"
```

Assembly requires a separate simulated `approved` decision for a draft and
a `needed` recommendation for that same assessment. Findings can remain
undecided. Missing, rejected and deferred decisions cannot authorize a draft.
When the reviewer approves a `needed` recommendation, assembly and complete
validation reject `not_needed`. If evidence contradicts the decision, return
`needs_clarification` with the explanation in `justification` and a blocking
question in `unresolved_questions`. Supply the decision to both commands.
Standalone agent validation checks the proposal without review context.
This local test interface neither collects nor authenticates human decisions.
Validation recomputes the complete output using the supplied inputs.
A failed command exits nonzero. Discard any redirected output on failure.

Assembly defaults to today's local date and reports the assumption on stderr.
Validation uses the recorded date unless you supply one to check. For an
existing page, pass `--same-release` to both commands only after confirming
release identity. An occupied date without confirmation or a version conflict
requires clarification. Extensions preserve the page ID, existing body blocks
in order and existing list entries. Optional change headings may move to H3.
The proposed page has review status even if the original was published.
The utility never writes it back or changes publication status.

Later orchestration can use the validated `content` string directly as MDX
for `create` or `extend`. Recheck the destination first, preserve existing
publication state, resolve outstanding links, regenerate `last_modified`
and run the normal documentation checks before review. JSON validation
does not establish link accuracy, editorial quality or publication readiness.

Use the agent schema for structured output. Its objects are closed, all
keys are required and `content` is nullable. Confirm support for patterns,
bounds and references with the selected model. Run the Python checks for
cross-field rules, embedded YAML and file comparisons. Regenerate both
schemas after changing the models and check for drift.

```bash
uv run python -m scripts.release_note schema
uv run python -m scripts.release_note schema --check
```

### Use a prompt for a narrower task

The [prompts directory](prompts/) provides helpers without the skills' staged
workflows. These prompts are transitional and will eventually be replaced
entirely by skills. Use an existing skill when it covers the task.

The current prompts are:

- [Author documentation](prompts/author-doc-page.md): create or substantially
  update a page using supplied metadata, a template, and product sources.
- [Review documentation style](prompts/review-doc-style.md): advisory review of
  clarity, audience fit, technical depth, duplication, and unsupported claims.
- [Input lists](prompts/copy-paste-inputs.md): prepare context for those prompts.

Provide the page goal, relevant source material, template, and metadata requested
by the prompt. Review the result and run the applicable checks; prompts do not
replace technical verification or validation.

## Set up the tools

Use a Git checkout with history available; date generation reads that history.
Match the versions installed by [CI](../.github/workflows/ci.yml): Python 3.12,
Node.js 22, the pinned Fern CLI, and Vale 3.22.0. Install uv and npm, then run:

```bash
uv sync --dev --locked
npm ci
FERN_VERSION=$(node -p "require('./fern/fern.config.json').version")
npm install -g "fern-api@${FERN_VERSION}"
```

Install Vale from the [Vale 3.22.0 release](https://github.com/vale-cli/vale/releases/tag/v3.22.0)
and confirm `vale --version`. The repository includes its Microsoft and project
styles. Local Fern preview also uses pnpm; make it available on your `PATH`.

`npm test` is a placeholder that fails. Use the named documentation checks in
[Validate changes](#validate-changes).

## Create a page

This section explains what a new page needs, how to choose its template, and how
to create and connect it to the documentation site. Use it to understand the
process or create a page manually; for guided authoring with review checkpoints,
use the [author-doc-page skill](../.agents/skills/author-doc-page/SKILL.md).

### Choose the purpose and template

Check navigation and existing coverage before adding a page. Establish its
reader goal, stable ID, content type, audience, and relevant product sources.
Use the content model to select metadata based on substantive coverage, not
passing mentions. Distinguish prerequisites, next steps, and related reading.

| Content type | Template |
| --- | --- |
| `overview` | [Overview](templates/overview.mdx) |
| `how_to` | [How-to](templates/how-to.mdx) |
| `tutorial` | [Tutorial](templates/tutorial.mdx) |
| `explanation` | [Explanation](templates/explanation.mdx) |
| `general_reference` | [General reference](templates/general-reference.mdx) |
| `eval_results` | [Evaluation results](templates/evaluation-results.mdx) |
| `release_note` | [Release note](templates/release-note.mdx) |

API endpoint reference pages come from OpenAPI. Glossary entries come from
YAML; [glossary-term.mdx](templates/glossary-term.mdx) illustrates their display
structure rather than serving as a page to edit directly.

### Initialize the page

Create the page and add basic metadata. Adapt this example to the selected metadata:

```bash
uv run python -m rag_service.commands.documentation.create_doc_page \
  --id ExampleGuide \
  --title "Example documentation page" \
  --description "Explain the planned topic and its purpose." \
  --content-type explanation \
  --topics topic-architecture \
  --audience primary \
  --path fern/docs/pages/architecture/example-documentation-page.mdx
```

This creates frontmatter with `lifecycle_status: draft` and updates the page
registry. It does not insert a subtitle, date, template body, or navigation entry.
It rejects existing files, reused IDs, unsupported controlled values, and paths
outside `fern/docs/pages/`. Filenames use lowercase kebab-case and `.mdx`.

Optional flags include `--components`, `--prerequisites`, `--next-steps`, and
`--related-pages`. List flags accept space-separated values; relationships use
page IDs. Inspect all flags with:

```bash
uv run python -m rag_service.commands.documentation.create_doc_page --help
```

### Write and connect the page

1. Add the required `subtitle` and the selected template's body.
2. Add type-specific metadata, such as `dataset_version` for evaluation results
   or `tags` for release notes.
3. Verify behavior and examples against authoritative sources. Keep evaluation
   findings tied to the specific dataset, configuration, and recorded run.
4. Add ordinary pages to `fern/docs.yml`. Changelog entries use the existing
   changelog tab instead of individual navigation entries.
5. Add useful links and page relationships. Keep page IDs stable.
6. Generate dates, preview, and validate using the procedures in this guide.

Reserve `related_pages` and the **Related pages** section for complementary
reading. Exclude pages linked elsewhere on the page, including links to
individual sections, prerequisites, and next steps. List the same destinations
in both places, using registered IDs in frontmatter and published paths in
the section. Omit both when no pages qualify.

Fern supplies the H1; start MDX bodies at H2. Use published site paths for
inter-page links and snippets for content that needs a shared source.

## Update an existing page

Edit the authored source and verify changed claims. Keep its ID stable. If a
filename, URL, or navigation location changes, update navigation and incoming
links. If an ID changes, update metadata references and regenerate the registry.

Use the writing guides and applicable template. After every substantive edit,
reassess all applicable metadata against the finished page, even if its scope
and frontmatter haven't changed. Check how the title, subtitle, description,
audience, content type, topics, components, and type-specific fields describe
what the reader can learn or do.

Compare [page relationships](content-model.yml) with the visible
prerequisites, next steps, and related pages. Follow the links to check the
role each destination serves. If you link a field reference in a procedure,
remove that destination from both `related_pages` and **Related pages**.
If it was the last entry, omit both. Keep direct dependencies in
`prerequisites` and logical follow-up tasks in `next_steps`.

Before handing off for review, correct discrepancies within scope and flag
others for follow-up. Reviewers independently check every affected page,
including unchanged metadata. Report pre-existing and new discrepancies,
which pages you checked, and any gaps in coverage.

Regenerate dates after substantive edits:

```bash
uv run python -m rag_service.commands.documentation.update_last_modified
```

New authored pages and pages with substantive uncommitted changes use today's
date; otherwise the date comes from the latest substantive Git change. Changes
only to `last_modified` are ignored. The glossary has its own generator-owned
date. Review all generated diffs and rerun date generation if edits or the
relevant date change before publication.

## Add a changelog entry

Consider each change separately. A single pull request can include changes
that belong in different places.

| Where to record the change | What qualifies |
| --- | --- |
| [Release notes](../fern/docs/pages/changelog/) | New, changed, or corrected service behavior, substantial improvements to how readers use the docs, and changes to how contributors author, review, validate, generate, preview, or publish docs. |
| [Internal changelog](CHANGELOG.md) | Changes to the documentation build, deployment, or publishing process that have no observable effect on readers or contributors. Add dated entries newest first. |
| Git history only | Routine edits and other internal maintenance, such as fixing a typo or refactoring a script without changing its behavior. |

For example, a new way to preview diagrams belongs in a release note. A change
to where the publishing workflow stages the same files belongs in the internal
changelog if readers and contributors see no difference.

### Write a release note

Use the release date for `fern/docs/pages/changelog/YYYY-MM-DD.mdx`. Extend an
existing entry only if it covers the same release. Preserve its ID, lifecycle
status, and unrelated content.

For a new entry, [initialize the page](#initialize-the-page) with
`create_doc_page`. Start with `lifecycle_status: draft`. Add a subtitle that
explains the impact and include `tags`. Include `version` only when you can
verify it. Fern already lists entries in the changelog tab.

Follow the [release note template](templates/release-note.mdx). For one change,
start with what changed and who it affects. For several changes, give each
change a descriptive H2. Use H3 for **Action required** or **Known limitations**
within a change. For a breaking change, explain the impact in the opening
paragraph.

When a new or updated page explains a change, link to it immediately after
the description. Link directly to repository guides. Exclude these destinations
from `related_pages` and **Related pages**. For a planned page, keep only the
inline placeholder in the draft and record the dependency in the handoff.
Replace the placeholder with the verified title and published path during
authoring. Reserve the optional **Related pages** section for additional
reading across the entire release note.

The status before publication depends on the workflow.

- **Standalone release note**—[add-changelog-entry](../.agents/skills/add-changelog-entry/SKILL.md)
  keeps a new entry in `draft` while it asks for publication approval and
  incorporates revisions. After approval, the skill finalizes the entry.
- **Staged documentation workflow**—[wf-release-note](../.agents/skills/wf-release-note/SKILL.md)
  sets the entry to `review` when it's ready for editorial and technical
  review. The skill stops after reporting its findings. The `review` status
  doesn't grant publication approval.

In both workflows, generate `last_modified` and [validate the entry](#validate-changes)
before handoff. Wait for explicit publication approval before setting `lifecycle_status`
to `published`. Then regenerate metadata and run production validation.

## Update terminology and the glossary

Use [terminology.md](terminology.md) for naming decisions and distinctions.
Use [glossary.yml](../docs/data/glossary.yml) for reader-facing definitions.
Resolve conflicting terminology before applying an affected definition.

Check where readers encounter a candidate term in `fern/docs/pages/`, as well as
other relevant documentation. Compare existing names, aliases, and concepts to
avoid duplicates. Verify project-specific meaning against implementation where
needed. Define useful concepts rather than every technical word or code symbol.

Edit the YAML source, then regenerate both the glossary and Vale vocabulary:

```bash
uv run python scripts/generate_glossary.py
```

The generator validates entries and relationships, renders
`fern/docs/pages/reference/glossary.mdx`, and builds
`styles/config/vocabularies/RAGService/accept.txt`. Its date is based on changes
to parsed term data; comments and top-level metadata do not advance the date.

For a spelling allowance without a glossary definition, edit
[manual-accept.txt](../styles/config/vocabularies/RAGService/manual-accept.txt)
and run the same generator. Vocabulary allowances do not override separate
terminology rules. Edit prose rules under `styles/RAGService/` and their
activation in `.vale.ini` when an authorized rule change is needed.

## Regenerate derived files

Edit the source of a generated file, then run its generator. Review source and
output changes together; do not patch generated outputs by hand.

| Output | Source or trigger | Command |
| --- | --- | --- |
| `page-registry.yml` | Add/remove pages; change IDs, content types, or archive status | `uv run python -m rag_service.commands.documentation.update_page_registry` |
| Authored-page `last_modified` | Substantive MDX edits and Git history | `uv run python -m rag_service.commands.documentation.update_last_modified` |
| Glossary and Vale vocabulary | `docs/data/glossary.yml` and `styles/config/vocabularies/RAGService/manual-accept.txt` | `uv run python scripts/generate_glossary.py` |
| `fern/openapi.yml` | FastAPI app, routes, models, and their descriptions | `uv run python -m rag_service.commands.generate_openapi` |
| [Release note schemas](#validate-a-structured-release-note) | `scripts/release_note_models.py` | `uv run python -m scripts.release_note schema` |
| [Documentation impact schemas](#validate-a-structured-documentation-impact-assessment) | `scripts/docs_impact_models.py` | `uv run python -m scripts.docs_impact schema` |

All listed commands support `--check`. The registry records active MDX page IDs
and content types plus generated API page IDs; it does not control navigation.
Page initialization already regenerates it. OpenAPI changes may also require
updates to prose guides and request/response examples.

## Preview the site

For the authored site directly:

```bash
fern docs dev
```

### Mermaid wrapper

Preview shared flowchart colors with the wrapper instead of `fern docs dev`:

```bash
python3 doc-infrastructure/scripts/fern_mermaid.py dev
```

Stop it with Ctrl+C. Review navigation, links, tables, components, code
examples, and diagrams in light and dark modes. Classes, other commands, and
publication information are in the [Mermaid guide](diagram-styles/README.md).

## Validate changes

Run the complete check from the repository root:

```bash
uv run python -m rag_service.commands.documentation.validate_docs
```

It checks the registry, frontmatter, content-type structure, Fern authoring
rules, MDX lint, generated dates, glossary outputs, Vale, OpenAPI freshness,
and Fern configuration. It stops at a failing stage.

Before merging into `main` or publishing, run:

```bash
uv run python -m rag_service.commands.documentation.validate_docs --production
```

Regular validation permits draft and review pages. Production requires every
MDX page under `fern/docs/pages/` to be `published` or `deprecated`, even when
omitted from navigation. It rejects archived pages and a Fern `draft` value
unless absent or explicitly `false`. Finalize unfinished pages or move them
outside that directory and remove their navigation and incoming references.

### Focused checks and coverage limits

| Check | Command |
| --- | --- |
| MDX page and template formatting | `npm run lint:docs` |
| Registry freshness | `uv run python -m rag_service.commands.documentation.update_page_registry --check` |
| Authored dates | `uv run python -m rag_service.commands.documentation.update_last_modified --check` |
| Glossary and vocabulary freshness | `uv run python scripts/generate_glossary.py --check` |
| OpenAPI freshness | `uv run python -m rag_service.commands.generate_openapi --check` |
| Prose on one help page | `vale fern/docs/pages/get-started/quickstart.mdx` |
| Source Fern configuration and API definition | `fern check` |

`lint:docs` collects only `.mdx` files in `fern/docs/pages/` and
`doc-infrastructure/templates/`, including the template fixtures. It does not
lint Markdown READMEs, guides, prompts, or skill files. The full validator's
Vale pass targets `fern/docs/pages/`; it is not a review of every repository
document. Review changed Markdown separately, including its links and commands.
Passing validation also does not prove technical accuracy or deployed behavior.

### Resolve failures

| Failure | Action |
| --- | --- |
| Invalid metadata or page relationship | Check the content model and registry; correct source IDs and regenerate when necessary. |
| Stale generated output | Run its generator and inspect the diff. |
| Missing or misplaced sections | Compare the page with its content-type template. |
| Vale error | Follow the named rule; make source or authorized rule changes rather than editing generated prose. |
| Fern configuration or link failure | Check navigation, published URLs, snippet paths, and API definitions. |
| Production lifecycle failure | Finalize the page or remove unfinished content from the published page tree. |
| Missing command or dependency | Complete the tool setup before rerunning validation. |

## Publish and verify

[GitHub Actions CI](../.github/workflows/ci.yml) publishes on pushes to `main`
and manual CI runs on `main`, after the test, WordPress MySQL rate-limit, and
dependency-audit jobs succeed. The test job uses production documentation
validation on `main` and regular validation on other refs.

1. Review source and generated changes, preview the site, and pass production
   validation.
2. Follow the repository's approval process to commit and integrate changes
   into `main`, then push when authorized.
3. Check the CI run for that commit and **Publish Fern documentation**.
4. Review the [published site](https://python-rag-service.docs.buildwithfern.com/)
   and the subsequent **Check published documentation links** job.

Publication skips a validated commit when remote `main` already has a newer
commit. Code-only changes can also trigger publication. To republish without a
new commit, run **Actions > CI > Run workflow** on `main`; the same checks apply.

CI needs the repository secret `FERN_TOKEN` for the organization configured in
`fern/fern.config.json`. The
[documentation link check](../.github/workflows/docs-link-check.yml) also runs
weekly on Monday and can be started manually. A link-check failure occurs after
publication and does not roll it back.
