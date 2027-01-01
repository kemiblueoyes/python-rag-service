"""Offline review lifecycle tests using a simulated GitHub Issue for PR 8."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from scripts import docs_issue_markdown as md
from scripts import docs_review as review
from scripts.docs_impact_run import Stop
from scripts.docs_issue import load_assessment
from scripts.docs_review_markdown import LIMIT, restore, snapshot, status

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "tests/fixtures/docs-impact-pr-8.simulated.json"
REPO = "kemiblueoyes/python-rag-service"
BOT = dict(id=41898282, type="Bot", login="github-actions[bot]")
OWNER = dict(id=11, type="User", login="writer")
ENV = dict(
    REVIEW_OWNER_ID="11",
    GITHUB_RUN_ID="702",
    GITHUB_RUN_ATTEMPT="1",
    DOCS_REVIEW_ENABLED="true",
    GITHUB_REPOSITORY=REPO,
)


def comment(cid, body, user=OWNER):
    return dict(
        id=cid,
        body=body,
        user=user,
        created_at="2026-12-31T01:00:00Z",
        updated_at="2026-12-31T01:00:00Z",
    )


class Fake(review.ReviewGitHub):
    def __init__(self, p):
        super().__init__(REPO, dry=False)
        self.issue = dict(number=9, state="open", user=BOT, title=p.title, body=p.body)
        self.comments = []
        self.writes = []

    def request(self, route, method="GET", data=None):
        if method != "GET":
            assert not self.dry and len(data["body"].encode()) <= LIMIT
            self.writes.append((route, method))
        if route == "issues/9":
            assert method == "GET"
            row = self.issue
        elif route.startswith("issues/9/comments?"):
            page = int(route.split("=")[-1])
            row = self.comments[(page - 1) * 100 : page * 100]
        elif route == "issues/9/comments":
            assert method == "POST"
            row = comment(
                max([x["id"] for x in self.comments] + [0]) + 1, data["body"], BOT
            )
            self.comments.append(row)
        else:
            assert route.startswith("issues/comments/")
            row = next(x for x in self.comments if str(x["id"]) == route.split("/")[-1])
            assert row["user"] == BOT
            if method == "PATCH":
                row["body"] = data["body"]
        return json.dumps(row).encode()

    def sync(self, mode="review", **kwargs):
        return review.sync(self, 9, 8, {**ENV, **kwargs}, mode)

    def submit(self, lines, user=OWNER, version=None):
        v = version or self.sync().current.version
        cid = max(x["id"] for x in self.comments) + 1
        row = comment(cid, f"/docs-review {v}\n{lines}", user)
        self.comments.append(row)
        return row


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(md, "line_count", lambda *args: 1000)
    p = md.render(
        load_assessment(FILE),
        md.Source(REPO, "Evaluation depth", 17, 1, None),
        md.sha(FILE.read_bytes()),
    )
    return Fake(p)


def test_initialize_and_revise(api, tmp_path):
    before = deepcopy(api.issue)
    with pytest.raises(Stop):
        api.sync()
    a = api.sync("initialize")
    assert a.current.version.endswith("-r1") and not any(a.decisions.values())
    assert "Describe how to set evaluation depth" in status(a)
    first = api.submit("F001 approve")
    copy = deepcopy(first)
    a = api.sync()
    assert (
        a.decisions["F001"].decision == "approved" and not a.decisions["release-note"]
    )
    api.submit("F001 reject — Already addressed\nrelease-note approve")
    a = api.sync()
    assert a.decisions["F001"].reason == "Already addressed"
    assert a.decisions["release-note"].decision == "approved"
    assert len(a.history) == 3 and first == copy and api.issue == before
    assert "Already addressed" in status(a) and "2026-12-31" in status(a)
    assert api.sync() == a
    assert len(api.writes) == 3
    path = tmp_path / "approval.json"
    path.write_text(a.model_dump_json())
    assert review.authorize(api, ENV, 9, 8, path, FILE, "release-note")
    for item in ["F001", "unknown"]:
        with pytest.raises(Stop):
            review.authorize(api, ENV, 9, 8, path, FILE, item)


@pytest.mark.parametrize(
    "lines",
    [
        "F001 approve\nF001 reject",
        "F009 defer",
        "F001 yes",
        "F001 approve\nunknown approve",
        "release-note approve — reason",
        "F001 reject — ",
        "F001 defer — " + "x" * 501,
        "",
        "F001 approve\nfree text",
    ],
)
def test_feedback_and_atomic_rejection(api, lines):
    api.sync("initialize")
    api.submit(lines)
    a = api.sync()
    assert not a.history and a.feedback and "correction" in status(a)


@pytest.mark.parametrize(
    "user",
    [BOT, dict(OWNER, id=20), dict(OWNER, type="Bot"), dict(OWNER, login="fake[bot]")],
)
def test_deny(api, user):
    api.sync("initialize")
    api.submit("F001 approve", user)
    assert not api.sync().history


def test_concurrent_comments_and_revocation(api):
    v = api.sync("initialize").current.version
    api.submit("F001 approve", version=v)
    api.submit("release-note defer — More time", version=v)
    api.submit("F001 defer — @team <unsafe>", dict(OWNER, id=22), v)
    a = api.sync(DOCS_REVIEWER_IDS="22")
    assert len(a.history) == 3 and a.decisions["F001"].reviewer_id == 22
    assert "@team" not in status(a) and "<unsafe>" not in status(a)
    b = api.sync()
    assert b.decisions["F001"] is None and b.history[-1].invalidated == "unauthorized"
    assert api.sync(DOCS_REVIEWER_IDS="22").decisions["F001"] is None


@pytest.mark.parametrize("kind", ["edited", "deleted"])
def test_invalidated_latest_never_restores_previous(api, kind):
    api.sync("initialize")
    api.submit("F001 approve")
    row = api.submit("F001 reject — Incorrect")
    api.sync()
    if kind == "edited":
        row["body"] = row["body"].replace("reject — Incorrect", "approve")
        row["updated_at"] = "2027-01-02T00:00:00Z"
    else:
        api.comments.remove(row)
    a = api.sync()
    assert not a.decisions["F001"] and a.history[-1].invalidated == kind


def test_stale_and_restored(api):
    v = api.sync("initialize").current.version
    api.submit("F001 approve")
    a = api.sync()
    assert api.sync("intake") == a
    original = api.issue["body"]
    assert api.sync("suspend").suspended
    with pytest.raises(Stop):
        api.sync()
    api.issue["body"] = md.render(
        load_assessment(FILE), md.Source(REPO, "Different", 18, 1, None), "b" * 64
    ).body
    assert api.sync("intake").current.revision == 2
    api.issue["body"] = original
    third = api.sync("intake")
    assert third.current.version == v[:-1] + "3"
    api.submit("F001 approve", version=v)
    assert api.sync().feedback and not any(api.sync().decisions.values())


def test_authorization_requires_current_verified_record(api, tmp_path):
    api.sync("initialize")
    api.submit("F001 approve")
    a = api.sync()
    path = tmp_path / "approval.json"

    def authorize():
        return review.authorize(api, ENV, 9, 8, path, FILE, "F001")

    with pytest.raises(FileNotFoundError):
        authorize()
    path.write_text("{}")
    with pytest.raises(ValidationError):
        authorize()
    path.write_text(a.model_dump_json())
    assert authorize()
    api.submit("F001 defer")
    with pytest.raises(Stop):
        authorize()
    api.sync()
    with pytest.raises(Stop):
        authorize()
    api.comments[0]["body"] += "changed"
    with pytest.raises(Stop):
        authorize()


def test_history_overflow(api):
    a = api.sync("initialize")
    for i in range(150):
        api.submit(f"F001 defer — {i} " + "y" * 400, version=a.current.version)
    a = api.sync()
    body, blocks = snapshot(a)
    assert (
        len(blocks) > 1
        and max(len(x.encode()) for x in [body, *blocks.values()]) <= LIMIT
    )
    assert len(restore(body, blocks).history) == 150
    assert api.sync() == a
    blocks.pop(next(iter(blocks)))
    with pytest.raises(Stop):
        restore(body, blocks)


def test_preview_disabled_and_closed(api):
    api.dry = True
    api.sync("initialize", DOCS_REVIEW_ENABLED="false")
    assert not api.writes
    api.dry = False
    with pytest.raises(Stop):
        api.sync("initialize", DOCS_REVIEW_ENABLED="false")
    api.issue["state"] = "closed"
    with pytest.raises(Stop):
        api.sync("initialize")


def test_workflow():
    workflow = yaml.load(
        (ROOT / ".github/workflows/docs-review.yml").read_text(), Loader=yaml.BaseLoader
    )
    assert set(workflow["on"]["issue_comment"]["types"]) == {
        "created",
        "edited",
        "deleted",
    }
    review_job = workflow["jobs"]["review"]
    assert review_job["permissions"] == {"issues": "write", "contents": "read"}
    assert review_job["concurrency"]["group"].startswith("docs-assessment-pr-")
    assert review_job["steps"][0]["with"]["ref"] == "${{ vars.DOCS_REVIEW_SHA }}"
    assert "OPENAI" not in str(workflow) and "environment" not in review_job


def test_retry_and_invalid_new_commands(api):
    v = api.sync("initialize").current.version
    api.submit("F001 approve", version=v)
    api.submit("F001 approve", version=v)
    api.submit("F001 reject", version="old")
    api.submit("release-note approve", version=v)["body"] = (
        "/docs-review\nrelease-note approve"
    )
    result = api.sync()
    assert len(result.history) == 1 and len(result.feedback) == 2
    assert result.decisions["F001"].decision == "approved"
    assert result.decisions["release-note"] is None


def test_unverified_or_changed_approval(api, tmp_path):
    api.sync("initialize")
    row = api.submit("F001 approve")
    a = api.sync()
    path = tmp_path / "approval.json"
    path.write_text(a.model_dump_json())

    def gate():
        return review.authorize(api, ENV, 9, 8, path, FILE, "F001")

    assert gate()
    alternative = tmp_path / "alternative.json"
    alternative.write_bytes(FILE.read_bytes() + b" ")
    with pytest.raises(Stop):
        review.authorize(api, ENV, 9, 8, path, alternative, "F001")
    with pytest.raises(Stop):
        review.authorize(
            api, {**ENV, "DOCS_REVIEW_ENABLED": "false"}, 9, 8, path, FILE, "F001"
        )
    api.comments.remove(row)
    with pytest.raises(Stop):
        gate()
    api.comments.clear()
    with pytest.raises(Stop):
        gate()


def test_reject_forged_vote(api, tmp_path):
    api.sync("initialize")
    api.submit("F001 reject")
    a = api.sync()
    a.history[0].decision = "approved"
    a.decisions = a.latest()
    api.comments[0]["body"] = snapshot(a)[0]
    path = tmp_path / "approval.json"
    path.write_text(a.model_dump_json())
    with pytest.raises(Stop, match="original human"):
        review.authorize(api, ENV, 9, 8, path, FILE, "F001")


def test_release_note_requires_recommendation(api):
    a = api.sync("initialize")
    a.current.recommendation = "not needed"
    with pytest.raises(Stop):
        review.command(
            f"/docs-review {a.current.version}\nrelease-note approve", a.current
        )


def test_intake_review_integration(api, tmp_path, monkeypatch):
    from scripts import docs_issue_github as github
    from scripts.docs_issue import publish

    monkeypatch.setattr(review, "ReviewGitHub", lambda *args, **kwargs: api)
    p = md.render(
        load_assessment(FILE),
        md.Source(REPO, "Evaluation depth", 17, 1, None),
        md.sha(FILE.read_bytes()),
    )
    client = github.GitHub(REPO, dry=False)
    monkeypatch.setattr(client, "pages", lambda route: iter([api.issue]))
    env = dict(ENV, RUNNER_TEMP=str(tmp_path))
    path = tmp_path / "preview.md"
    assert "Skip" in publish(client, p, path, env)
    assert len(api.comments) == 1
    api.submit("F001 approve")
    assert api.sync().decisions["F001"]
    assert "Skip" in publish(client, p, path, env)
    assert api.sync().decisions["F001"]
    assert (tmp_path / "review/approval.json").exists()
    from dataclasses import replace

    assert "Flag" in publish(client, replace(p, actionable=False), path, env)
    with pytest.raises(Stop, match="suspended"):
        api.sync()


def test_status_race(api, monkeypatch):
    api.sync("initialize")
    api.submit("F001 approve")
    get = api.get

    def race(route):
        if route.startswith("issues/comments"):
            return dict(get(route), body="edited concurrently")
        return get(route)

    monkeypatch.setattr(api, "get", race)
    with pytest.raises(Stop, match="Concurrent"):
        api.sync()


def test_review_schema(api):
    from jsonschema import Draft202012Validator

    data = api.sync("initialize")
    validator = Draft202012Validator(json.loads(review.SCHEMA.read_text()))
    validator.validate(data.model_dump(mode="json"))
    assert not validator.is_valid({"decisions": {}})


def test_simulated_record():
    path = ROOT / "tests/fixtures/docs-review-pr-8.simulated.json"
    record = review.Approval.model_validate_json(path.read_bytes())
    review.validate_record(record)
    assert record.decisions["F001"].decision == "approved"
    assert record.decisions["release-note"].reason == "Awaiting review"


def test_late_authorization_and_edited_discussion(api):
    v = api.sync("initialize").current.version
    api.submit("F001 approve", dict(OWNER, id=22), version=v)
    api.sync()
    assert not api.sync(DOCS_REVIEWER_IDS="22").history
    row = api.submit("F001 approve", version=v)
    row["updated_at"] = "2027-01-01T00:00:00Z"
    result = api.sync()
    assert result.feedback and not result.history


def test_review_client_restricts_writes():
    api = review.ReviewGitHub(REPO, dry=False)
    with pytest.raises(Stop):
        api.request("issues/9", "PATCH", {"body": "no"})
    api.dry = True
    with pytest.raises(Stop):
        api.request("issues/comments/1", "PATCH", {"body": "no"})
