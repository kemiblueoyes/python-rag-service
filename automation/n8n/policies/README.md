# Retrieval quality policy files

The RAG Indexing workflow reads two working files from this directory:

- `retrieval-quality-policy.json` — rules for comparing a retrieval
  evaluation with the approved baseline
- `approved-retrieval-baseline.json` — the reviewed retrieval results used
  as that comparison point

The repository ships templates in `examples/`. Those files record historical
results for dataset `doc-landscape-baseline` version 1.7.
They show the expected structure. They are not your approved baseline, and
the workflow does not load files from `examples/` as the working policy or
baseline.

Copy the templates to the working filenames in this directory, then replace
the historical identity, metrics, configuration, known failures, and
verification records with values from your own reviewed evaluation. Don't
enable scheduled execution until those working files describe your
deployment. Don't leave `example.*` files in this directory next to the
working files.

Don't replace an approved baseline after a successful run, a retry, an
improvement, or resolution of a known failure. Replace it only after an
explicit baseline review.

## Create the working files from the examples

From the repository root:

```bash
cp automation/n8n/policies/examples/example.retrieval-quality-policy.json \
  automation/n8n/policies/retrieval-quality-policy.json
cp automation/n8n/policies/examples/example.approved-retrieval-baseline.json \
  automation/n8n/policies/approved-retrieval-baseline.json
```

The working filenames stay `retrieval-quality-policy.json` and
`approved-retrieval-baseline.json`. Git ignores those copies so local
deployment files are not committed. Keep the templates in `examples/`
unchanged.

Copying the examples is not enough. The copied files still contain The Doc
Landscape dataset identity, metrics, and verification records until you
replace them.

## Prepare your evaluation dataset

[Create an evaluation dataset](../../../fern/docs/pages/evaluate/create-an-evaluation-dataset.mdx)
from your indexed content. Give the dataset its own `dataset_id` and `version`. Review the draft's
queries, source judgments, and expected answers before you install it at
`evaluation/datasets/baseline.json` in the runner's checkout. The runner reads this fixed path.

See the [Evaluation framework reference](../../../fern/docs/pages/reference/evaluation-framework-reference.mdx)
for candidate and dataset fields.

## Run retrieval evaluation and review the results

[Submit a retrieval evaluation through the operations runner](../../../fern/docs/pages/operations/run-operations-runner.mdx#submit-retrieval-evaluation-and-inspect-reports)
and poll the job until it finishes. A `succeeded` status means the runner wrote the reports.
Review the results before you decide whether retrieval quality is acceptable.

You can [run the evaluation from the command line](../../../fern/docs/pages/evaluate/run-the-evaluation.mdx)
to investigate retrieval quality. The reports alone lack the runner job ID and the full
retrieval configuration you need for the n8n baseline.

Inspect the job's `result.summary`, `result.failed_case_ids`, and
`result.retrieval_configuration`. Open the JSON and Markdown files listed in
`result.report_paths` on the runner's computer. Review each failure before
you treat the run as a candidate baseline. Correct unacceptable failures and
evaluate again.

Retain the JSON report and complete job response under `evidence/` using
names that identify your dataset and run. Those evidence files stay local.

## Establish your approved baseline

Edit `approved-retrieval-baseline.json`. Use your reviewed evaluation job,
not the example's historical values:

| Field | Value to use |
| --- | --- |
| `baseline_id` | A unique identifier for your approved dataset and run |
| `dataset_id`, `dataset_version`, `generated_at` | Values from the job's `result` |
| `summary` | The complete, unrounded `result.summary` |
| `retrieval_configuration` | That job's complete `result.retrieval_configuration` |
| `k` | That job's `result.retrieval_configuration.k` |
| `known_failed_case_ids` | Failures you reviewed and accepted, or `[]` |
| `configuration_evidence` | Records of that same job and your configuration checks |

Use `result.failed_case_ids` to identify failures for review. Don't carry
over `multi-section-001` or automatically accept every failed case. The
runner does not create the approved-baseline file for you.

Set `configuration_evidence.verification_status` to
`recorded_settings_match` only after you confirm that the job's dataset
identity, case counts, and retrieval configuration match the baseline you
are approving. Don't copy the example's job ID, timestamps, or provenance
note.

## Configure your quality policy

Edit `retrieval-quality-policy.json`. Set `policy_id` to an identifier for
your deployment. The workflow requires a nonempty `policy_id`; it does not
require a specific value or a matching change in the workflow code.

Update `scope` to describe your evaluation coverage. Choose a `minimum` and
`maximum_decline` for each metric in `metric_rules` from your reviewed
results and quality requirements. The example limits are historical values
from dataset 1.7, not recommended thresholds for every dataset. Keep
`baseline_file` set to `approved-retrieval-baseline.json`. Keep
`schema_version: 1` and `policy_version: 1` in both working files: the
included comparator supports that format and policy version.

Set `activation.configuration_verified` to `true` only after you have
reviewed your own evaluation results and verified the working files. Don't
set it only to bypass the workflow's checks.

## Mount the policy files in Docker n8n

Mount `automation/n8n/policies` read-only into the n8n container so the
workflow can access the working files. For example, add this entry to the
existing n8n service's Docker Compose `volumes` list, keeping the service's
other mounts:

```yaml
volumes:
  - "./automation/n8n/policies:/opt/rag-policies:ro"
```

Recreate the n8n container through its existing deployment procedure so the
mount takes effect. Confirm that file-access restrictions allow
`/opt/rag-policies`. Without this mount, the n8n container doesn't include
the repository checkout.

The workflow checks that these two files exist, then reads and parses them:

- `/opt/rag-policies/retrieval-quality-policy.json`
- `/opt/rag-policies/approved-retrieval-baseline.json`

If a working file is missing, the workflow stops and names each missing
file. It does not use the templates in `examples/` instead. Load both working files
once at the start of each execution, and keep that snapshot for retries.
Check `schema_version`, `policy_version`, `policy_id`, and configuration
verification before you compare results. If loading or validation fails,
stop the comparison and report the specific error. Don't record that run as
passed.

When you deploy another reviewed pair, pause scheduled executions, replace
the working policy and baseline together, verify them, then resume. Don't
let a new execution load a partially updated pair.

The RAG Indexing workflow
(`automation/n8n/workflows/rag-indexing-workflow.json`) loads these working
files, compares retrieval results, and routes confirmed regressions to Jira.
Importing the workflow doesn't verify your deployment configuration. In your
n8n instance, configure and verify the policy-file mount, runner and Jira
credentials, Jira project and issue type, schedule, and failure-alert
workflow.

See [Set up n8n workflow](../../../fern/docs/pages/operations/set-up-n8n-workflow.mdx)
for credential, schedule, and verification steps.

## Verify the configuration before scheduled execution

Keep scheduled execution disabled until the working files describe your
deployment.

Check that the container can read and parse both working files:

```bash
docker compose exec -T n8n node -e '
const fs = require("node:fs");
for (const name of ["retrieval-quality-policy.json", "approved-retrieval-baseline.json"]) {
  const data = JSON.parse(fs.readFileSync(`/opt/rag-policies/${name}`, "utf8"));
  console.log(JSON.stringify({file: name, schema_version: data.schema_version,
    policy_version: data.policy_version, policy_id: data.policy_id,
    baseline_id: data.baseline_id}, null, 2));
}
'
```

Confirm schema and policy version 1 for both files, and that `policy_id` and
`baseline_id` identify your deployment rather than the example. Then in the
n8n editor, run **Check policy files**, **Read policy files**, **Parse
policy files**, and **Prepare quality rules**. Don't run the indexing nodes
yet. **Prepare quality rules** must produce one output item with both
`policy` and `baseline`.

If loading fails, check the mount source, file permissions, permitted path,
JSON syntax, working filenames, and the reported version or verification
error. Files in `examples/` and anything under `evidence/` are not
substitutes for the working files.

Confirm the loaded baseline identifies your dataset and approved run, and
the loaded policy has your chosen `policy_id` and metric limits. Don't copy
baseline settings into an evaluation result to make it appear comparable.

## Compare retrieval results with the baseline

Normalize runner results and report metadata to the field names in
`retrieval-quality-policy.json`. For runner results, read top-level `k` from
`retrieval_configuration.k`. The stored report already uses top-level `k`. A
command-line report doesn't include the full retrieval configuration. Don't
copy the baseline configuration into that report. Associate the
configuration with the evaluation job that produced the report before you
compare.

Use the first matching outcome, in this order: `operational_failure`,
`needs_review`, `quality_failed`, then `passed`. A missing or null required
metric is unavailable, so the outcome is `needs_review`. A supplied
non-number, non-finite value, or value outside the inclusive range 0 to 1 is
malformed, so the outcome is `operational_failure`. When case-count or
coverage metadata is missing, return `needs_review`. When counts or case
outcomes contradict each other, return `operational_failure`. To identify
new failures, require either complete case outcomes (`case_id` and a
boolean `passed`) or the runner's `failed_case_ids` list.

Compare the unrounded decimal values. A metric passes when it meets its
minimum and its maximum decline, including exact equality. Don't round the
baseline or the published metrics. Use decimal-safe comparisons so binary
floating-point subtraction doesn't turn an exact boundary into a failure,
and test equality explicitly. Record every metric breach and every newly
failed case. A maximum-decline breach or a newly failed case qualifies for
the Jira regression route in the RAG Indexing workflow. Configure and
verify that integration before you enable scheduled runs. Known failures
recorded in your approved baseline remain visible on a quality pass; they
do not by themselves fail the policy.

Record these fields in every outcome, as the policy declares:
`indexing_job_id`, `evaluation_job_id`, `n8n_execution_id`, `policy_version`,
`dataset_version`, `report_paths`, and `reasons`. When a context field is
unavailable, leave it null and record a reason. Don't invent an ID.
Comparability doesn't require a corpus fingerprint, because indexing is
expected to change source content. A reviewed change to labels or
references requires a new dataset version and a baseline review.
