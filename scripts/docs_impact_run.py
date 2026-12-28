"""Read-only GitHub Actions adapter for the documentation impact skill."""

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from pydantic import ValidationError

from scripts import docs_impact as impact
from scripts import docs_intake as intake
from scripts.docs_impact_models import ImpactAssessment, ImpactConclusions
from scripts.docs_impact_summary import render

# Standard USD per million tokens: uncached input, cached input, output.
RATES = {"gpt-5.4-mini": (0.75, 0.075, 4.50), "gpt-5.4": (2.50, 0.25, 15.0)}
TARGET_CENTS = 1000
RESERVE_CENTS = 100
Record = dict[str, Any]


class Stop(ValueError):
    """Safe diagnostic for the report. Never include untrusted payloads."""


def allowance(env: dict[str, str], month: str) -> int:
    if env["GITHUB_REF"] not in {
        "refs/heads/main",
        "refs/heads/dev",
        "refs/heads/test/docs-workflow",
    }:
        raise Stop("Use a trusted branch for assessment.")
    if env["IMPACT_MODEL"] not in RATES:
        raise Stop("Unsupported model. Choose a model with reviewed pricing.")
    if env.get("HAS_KEY") != "true":
        raise Stop("Set DOCS_OPENAI_API_KEY in the docs-impact environment.")
    # One run number per workflow, including concurrent dispatches. No reruns.
    grant = env.get("GRANT", "").split(":")
    if (
        env["GITHUB_RUN_ATTEMPT"] != "1"
        or len(grant) != 4
        or grant[:3] != [month, env["GITHUB_RUN_NUMBER"], env["PR_NUMBER"]]
        or not re.fullmatch(r"[0-9]{1,4}", grant[3])
    ):
        raise Stop("Budget blocked. Review spend and grant this month, run and PR.")
    spent = int(grant[3])
    if spent + RESERVE_CENTS > TARGET_CENTS:
        raise Stop("Budget blocked. Less than $1 remains in the $10 monthly target.")
    return spent


def evidence(path: Path, env: dict[str, str]) -> impact.Intake:
    if hashlib.sha256(path.read_bytes()).hexdigest() != env["EVIDENCE_SHA256"]:
        raise Stop("Intake checksum mismatch. Rerun evidence collection.")
    raw = impact.read_json(path)
    verified = impact.Intake.model_validate(raw)
    verified.scope()
    if not all(
        raw["pr"].get(k) for k in ("title", "merged_at", "source", "head_sha")
    ) or ("description" not in raw["pr"]):
        raise Stop("Incomplete PR metadata. Rerun intake.")
    if (
        verified.repository != env["GITHUB_REPOSITORY"]
        or str(verified.number) != env["PR_NUMBER"]
        or raw.get("workflow_sha") != env["GITHUB_SHA"]
        or raw.get("event") != env["GITHUB_EVENT_NAME"]
        or env["DRY_RUN"] not in ("true", "false")
        or raw.get("dry_run") is not (env["DRY_RUN"] == "true")
        or (verified.pr.target != "dev" and not raw["dry_run"])
    ):
        raise Stop("Intake identity or dry-run mismatch. Rerun the full workflow.")
    return verified


def verify_checkout(root: Path, item: impact.Intake) -> None:
    fields = impact.checkout_fields(root)
    if (
        fields["checkout_path"] != str(root.resolve())
        or fields["checkout_revision"] != item.pr.merge_sha
        or fields["local_modifications"]
    ):
        raise Stop("Assessment checkout must be clean at the exact intake merge SHA.")


def prepare(work: Path, env: dict[str, str], report: Record) -> None:
    report["error"] = "Missing or invalid docs-intake.json. Rerun intake."
    item = evidence(work / "evidence/docs-intake.json", env)
    report["merged_revision"] = item.pr.merge_sha
    report["error"] = "Assessment schemas are stale. Regenerate both from Pydantic."
    impact.generate(check=True)
    for name in impact.schema_files():
        Draft202012Validator.check_schema(impact.read_json(impact.SCHEMAS / name))
    report["error"] = "Cannot check out the merge. Check full history and intake SHA."
    root = work / "product"
    if (
        intake.git(Path.cwd(), "rev-parse", "HEAD").decode().strip()
        != env["GITHUB_SHA"]
    ):
        raise Stop("Trusted checkout differs from the workflow revision.")
    root.mkdir()
    intake.checkout(root, item.pr.merge_sha)
    verify_checkout(root, item)
    if env.get("ENABLED") != "true":
        report.update(status="disabled", error=None)
        return
    report["reported_month_spend_cents"] = allowance(
        env, datetime.now(UTC).strftime("%Y-%m")
    )
    report["planned_reserve_cents"] = RESERVE_CENTS
    report.update(status="ready", error=None, started=time.time())


def validate_json(path: Path, suffix: str) -> Record:
    data = impact.read_json(path)
    if not isinstance(data, dict):
        raise Stop(f"{path.name} must contain a JSON object.")
    schema = impact.read_json(impact.SCHEMAS / f"wf-docs-impact{suffix}.v1.schema.json")
    error = next(Draft202012Validator(schema).iter_errors(data), None)
    if error:
        # Include only schema-defined names and array indices, not input values.
        raise Stop(
            f"{path.name} fails JSON Schema at {error.json_path} "
            f"({error.validator}). Inspect the raw conclusions."
        )
    return data


def assess(work: Path, env: dict[str, str], report: Record) -> ImpactAssessment:
    root = work / "product"
    output = work / "results"
    report["error"] = "Intake or checkout verification failed after execution."
    item = evidence(work / "evidence/docs-intake.json", env)
    verify_checkout(root, item)
    report["error"] = "Missing or malformed conclusions.json. Check Codex output."
    raw = validate_json(output / "conclusions.json", ".agent")
    report["error"] = "Agent conclusions failed Pydantic validation."
    agent = ImpactConclusions.model_validate(raw)
    report["error"] = "Assembly failed. Check scope and commit-specific citations."
    result = impact.assemble(agent, item, root)
    temp = work / "candidate.json"
    temp.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    report["error"] = "Complete assessment failed schema or scope validation."
    saved = ImpactAssessment.model_validate(validate_json(temp, ""))
    impact.verify_scope(saved, item, root)
    if saved.model_dump(include=set(ImpactConclusions.model_fields)) != raw:
        raise Stop("Assembly changed the agent conclusions.")
    verify_checkout(root, item)
    temp.replace(output / "assessment.json")
    return saved


def usage(home: Path, model: str) -> Record:
    """Best-effort CLI telemetry. Never upload the sessions or parse model prose."""
    sessions = list((home / "sessions").rglob("*.jsonl"))
    if len(sessions) != 1:
        return {}
    totals = None
    with sessions[0].open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            payload = event.get("payload")
            if (
                event.get("type") == "event_msg"
                and isinstance(payload, dict)
                and payload.get("type") == "token_count"
                and payload.get("info")
            ):
                totals = payload["info"]["total_token_usage"]
    if not totals:
        return {}
    counts = {
        k: totals[k] for k in ("input_tokens", "cached_input_tokens", "output_tokens")
    }
    if any(type(v) is not int or v < 0 for v in counts.values()):
        return {}
    cached = counts["cached_input_tokens"]
    uncached = counts["input_tokens"] - cached
    if uncached < 0:
        return {}
    a, b, c = RATES[model]
    cost = (uncached * a + cached * b + counts["output_tokens"] * c) / 1_000_000
    return {"usage": counts, "estimated_usd": round(cost, 6)}


def finish(work: Path, env: dict[str, str], report: Record) -> ImpactAssessment | None:
    if report["status"] == "disabled" and env["GATE_RESULT"] == "success":
        return None
    if report["status"] != "ready" or env["GATE_RESULT"] != "success":
        raise Stop(report.get("error") or "Preflight failed. Inspect the setup steps.")
    report["duration_seconds"] = round(time.time() - report["started"], 2)
    report["action_result"] = env["ACTION_RESULT"]
    try:
        report.update(usage(Path(env["RUNNER_TEMP"]) / "impact-codex", report["model"]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        report["usage_warning"] = "CLI token totals unavailable."
    if env["ACTION_RESULT"] != "success":
        if env["ACTION_RESULT"] == "cancelled" or report["duration_seconds"] >= 1200:
            raise Stop("Codex timed out or was cancelled. Check usage before retrying.")
        raise Stop(
            "Codex failed. Check actor access, API key, model and schema "
            "support in the action log. Do not retry invalid schemas."
        )
    result = assess(work, env, report)
    report.update(status="validated", error=None)
    return result


def main(mode: str) -> int:
    env = dict(os.environ)
    work = Path(env["GITHUB_WORKSPACE"])
    folder = work / "results"
    folder.mkdir(exist_ok=True)
    path = folder / "execution.json"
    result = None
    report: Record = {
        "skill": "wf-docs-impact",
        "pr": env["PR_NUMBER"],
        "run_id": env["GITHUB_RUN_ID"],
        "run_number": env["GITHUB_RUN_NUMBER"],
        "attempt": env["GITHUB_RUN_ATTEMPT"],
        "workflow_sha": env["GITHUB_SHA"],
        "event": env["GITHUB_EVENT_NAME"],
        "dry_run": env["DRY_RUN"] == "true",
        "model": env["IMPACT_MODEL"],
        "status": "failed",
        "usage": None,
        "estimated_usd": None,
        "duration_seconds": None,
        "workflow_retries": 0,
        "monthly_target_cents": TARGET_CENTS,
        "error": "Check workflow setup and run inputs.",
    }
    try:
        if mode == "prepare":
            prepare(work, env, report)
            if report["status"] == "ready":
                with open(env["GITHUB_OUTPUT"], "a") as out:
                    print("execute=true", file=out)
        elif mode == "finish":
            report = impact.read_json(path)
            result = finish(work, env, report)
        else:
            raise Stop("Use prepare or finish.")
    except SchemaError:
        report.update(
            status="failed", error="Invalid schema. Check the generated files."
        )
    except Stop as exc:
        report.update(status="failed", error=str(exc))
    except ValidationError as exc:
        error = exc.errors(include_input=False)[0]
        location = ".".join(str(k) for k in error["loc"]) or "logical consistency"
        report.update(status="failed", error=f"{report['error']} Check {location}.")
    except (
        OSError,
        ValueError,
        subprocess.CalledProcessError,
        KeyError,
        TypeError,
        RecursionError,
    ):
        report["status"] = "failed"
        if not report.get("error"):
            report["error"] = "Cannot access workflow files. Inspect the runner logs."
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if mode == "finish":
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            print(render(report, result), file=out)
    if report["status"] == "failed":
        print(report["error"], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
