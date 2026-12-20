from pathlib import Path

import pytest

from rag_service.commands.documentation.validate_doc_structure import (
    validate_document_structure,
    validate_paths,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

TEST_TEMPLATE_DIR = (
    REPO_ROOT
    / "doc-infrastructure"
    / "templates"
    / "test-templates"
)

PAGE_FIXTURES = [
    TEST_TEMPLATE_DIR / "overview_Home.mdx",
    TEST_TEMPLATE_DIR / "how-to_Search-documentation.mdx",
    TEST_TEMPLATE_DIR / "tutorial_Build-inspect-your-first-doc-index.mdx",
    TEST_TEMPLATE_DIR / "explanation_Retrieval-pipeline.mdx",
    TEST_TEMPLATE_DIR / "general-reference_Configuration-reference.mdx",
    TEST_TEMPLATE_DIR / "general-reference_Glossary.mdx",
    TEST_TEMPLATE_DIR / "evaluation-results_Recorded-evaluation-results.mdx",
    TEST_TEMPLATE_DIR / "release-note_Hybrid-retrieval.mdx",
]


def test_realistic_page_templates_pass_structure_validation() -> None:
    errors = validate_paths(PAGE_FIXTURES)

    assert errors == []


def test_h1_is_rejected(tmp_path: Path) -> None:
    page = tmp_path / "h1.mdx"
    page.write_text(
        """\
---
id: Test
title: Test
subtitle: Test
description: Test
content_type: general_reference
lifecycle_status: draft
topics: [topic-architecture]
last_modified: 2026-09-20
---

# Test

## Reference information
""",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    assert any(
        "must not contain an H1" in error
        for error in errors
    )


def test_overview_requires_key_capabilities(
    tmp_path: Path,
) -> None:
    page = tmp_path / "overview.mdx"
    page.write_text(
        """\
---
id: Test
title: Test
subtitle: Test
description: Test
content_type: overview
lifecycle_status: draft
topics: [topic-architecture]
last_modified: 2026-09-20
---

Introduction.

## Next steps

Continue.
""",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    assert any(
        "missing required H2 heading 'Key capabilities'"
        in error
        for error in errors
    )


def test_how_to_requires_steps_component(
    tmp_path: Path,
) -> None:
    page = tmp_path / "how-to.mdx"
    page.write_text(
        """\
---
id: Test
title: Test
subtitle: Test
description: Test
content_type: how_to
lifecycle_status: draft
topics: [topic-api]
last_modified: 2026-09-20
---

Complete the task.

## Next steps

Continue.
""",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    assert any(
        "must contain exactly one <Steps> component"
        in error
        for error in errors
    )


def test_how_to_rejects_goal_heading(
    tmp_path: Path,
) -> None:
    page = tmp_path / "goal.mdx"
    page.write_text(
        """\
---
id: Test
title: Test
subtitle: Test
description: Test
content_type: how_to
lifecycle_status: draft
topics: [topic-api]
last_modified: 2026-09-20
---

## Goal

Complete the task.

<Steps toc={true}>

## Do the thing

Do it.

</Steps>
""",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    assert any(
        "must not use an H2 'Goal' heading"
        in error
        for error in errors
    )


def test_tutorial_requires_what_you_learned(
    tmp_path: Path,
) -> None:
    page = tmp_path / "tutorial.mdx"
    page.write_text(
        """\
---
id: Test
title: Test
subtitle: Test
description: Test
content_type: tutorial
lifecycle_status: draft
topics: [topic-indexing]
last_modified: 2026-09-20
---

Introduction.

## Prerequisites

Requirements.

<Steps toc={true}>

## Build something

Build it.

</Steps>

## Next steps

Continue.
""",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    assert any(
        "missing required H2 heading 'What you learned'"
        in error
        for error in errors
    )


@pytest.mark.parametrize(
    ("sections", "expected_error"),
    [
        ("## Context\n\n## Next steps", None),
        ("## Context\n\n## Next steps\n\n## Related pages", None),
        (
            "## Context\n\n## Related pages\n\n## Next steps",
            "'Next steps' must appear before 'Related pages'",
        ),
        ("## Context", "missing required H2 heading 'Next steps'"),
        ("## Next steps\n\n## Related pages", "at least one semantic H2 section"),
    ],
)
def test_explanation_sections(
    tmp_path: Path,
    sections: str,
    expected_error: str | None,
) -> None:
    page = tmp_path / "explanation.mdx"
    page.write_text(
        f"---\ncontent_type: explanation\n---\n\n{sections}\n",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    if expected_error is None:
        assert errors == []
    else:
        assert len(errors) == 1
        assert expected_error in errors[0]


def test_eval_results_requires_results_section(
    tmp_path: Path,
) -> None:
    page = tmp_path / "evaluation.mdx"
    page.write_text(
        """\
---
id: Test
title: Test
subtitle: Test
description: Test
content_type: eval_results
lifecycle_status: draft
topics: [topic-evaluation]
dataset_version: test
last_modified: 2026-09-20
---

Introduction.

## Evaluation dataset

Dataset.

## Findings

Findings.

## Limitations

Limitations.
""",
        encoding="utf-8",
    )

    errors = validate_document_structure(page)

    assert any(
        "must contain at least one H2 results section"
        in error
        for error in errors
    )


@pytest.mark.parametrize(
    ("body", "expected_error"),
    [
        ("Search now includes keyword matches.", None),
        ("Change.\n## Related pages\n- [Guide](/docs/guide)", None),
        (
            "Change.\n## Known limitations\nLocal only.\n"
            "## Related pages\n- [Guide](/docs/guide)",
            None,
        ),
        (
            "## Search\nA.\n## Indexing\nB.\n### Action required\nRun it.\n"
            "## Related pages\n- [Guide](/docs/guide)",
            None,
        ),
        ("## Related pages\n- [Guide](/docs/guide)", "describe the change"),
        ("## Search\nA.\n## Related pages\nB.", "single change"),
        ("Change.\n### Related pages\nA.", "use H2"),
        ("## Search\nA.\n## Indexing\nB.\n### Related pages\nC.", "use H2"),
        ("Change.\n## Related pages\nA.\n## Related pages\nB.", "duplicate"),
        ("Change.\n## Related pages\nA.\n## Known limitations\nB.", "last section"),
        ("## Search\nA.\n## Related pages\nB.\n## Indexing\nC.", "last section"),
        (
            "New key.\n## Action required\nSet it.\n## Known limitations\nLocal only.",
            None,
        ),
        ("New key.\n## Known limitations\nLocal only.", None),
        ("Search.\n```md\n## What's changed\n```", None),
        (
            "## Search\nNew key.\n### Action required\nSet it.\n"
            "### Known limitations\nLocal only.\n## Indexing\nNew job.\n"
            "### Action required\nRun it.\n### Known limitations\nManual only.",
            None,
        ),
        ("", "describe the change"),
        ("## Action required\nSet it.", "describe the change"),
        ("Change.\n### Action required\nSet it.", "use H2"),
        ("Change.\n## Action required\nA.\n## Action required\nB.", "duplicate"),
        (
            "Change.\n## Known limitations\nA.\n## Action required\nB.",
            "must appear before",
        ),
        ("## Search\nChange.", "single change"),
        ("Intro.\n## Search\nA.\n## Indexing\nB.", "start multiple changes"),
        ("## Search\n## Indexing\nB.", "missing description for 'Search'"),
        ("## Search\nA.\n## Indexing", "missing description for 'Indexing'"),
        ("## Search\nSee [Guide](/docs).\n## Indexing\nB.", "missing description"),
        ("## Search\n{/* draft */}\n## Indexing\nB.", "missing description"),
        ("## Search\n### Action required\nA.\n## Indexing\nB.", "missing description"),
        ("## Search\nA.\n## Action required\nB.\n## Indexing\nC.", "use H3"),
        ("## Search\nA.\n## Indexing\nB.\n#### Known limitations\nC.", "use H3"),
        ("### Action required\nA.\n## Search\nB.\n## Indexing\nC.", "preceding change"),
        (
            "## Search\nA.\n### Known limitations\nB.\n### Action required\nC.\n"
            "## Indexing\nD.",
            "must appear before",
        ),
        (
            "## Search\nA.\n## Indexing\nB.\n### Known limitations\nC.\n"
            "### Action required\nD.",
            "must appear before",
        ),
        (
            "## Search\nA.\n### Known limitations\nB.\n### Known limitations\nC.\n"
            "## Indexing\nD.",
            "duplicate",
        ),
        ("## What's changed\nA.\n## Related documentation\nB.", "retired"),
        ("## What’s changed\nA.", "retired"),
        ("## Related documentation\nB.", "retired"),
        ("## Upgrade or migration\nB.", "retired"),
        ("## Breaking changes\nB.", "retired"),
        ("## Known issues\nB.", "retired"),
    ],
)
def test_release_note_structure(
    tmp_path: Path,
    body: str,
    expected_error: str | None,
) -> None:
    page = tmp_path / "release-note.mdx"
    page.write_text(f"---\ncontent_type: release_note\n---\n{body}\n", encoding="utf-8")
    errors = validate_document_structure(page)
    if expected_error is None:
        assert errors == []
    else:
        assert any(expected_error in error for error in errors)
