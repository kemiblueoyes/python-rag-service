# Attribution

This repository is MIT, Copyright (c) 2026 Kemi. That license covers material created in this repository. It does not relicense upstream material. Changed wording does not by itself make reused upstream expression MIT-licensed.

The workflow skills under `.agents/skills/wf-*` were written for this repository from its documentation map, guides, templates, and commands. No upstream skill file was imported. The notes below record what was consulted, the license that applies to that upstream work, and the nature of the reuse.

Nature means one of three things:

- **Imported file.** An upstream file was copied. The upstream license applies to that copy.
- **Reused expression.** Distinctive upstream wording, structure, or a close paraphrase was carried into a local file. That portion keeps the upstream license and notice.
- **Consulted reference.** The local skill uses a general method. Its instructions were written here. The upstream work is a reference, not the license of the local text.

Inspection dates are the default-branch HEAD and the last commit that changed the upstream component path, as retrieved on 2026-12-09.

## Awesome Copilot, documentation impact

- Upstream repository: <https://github.com/github/awesome-copilot>
- Original path: `skills/docs-sync-audit/` (`SKILL.md`, `scripts/docs_drift.py`)
- Path commit: `f32d7c320dea21594952931b67841b596dece208` (2026-09-07)
- Inspection HEAD: `a79765242d31b158ce279f11a88f7eb155a52aea` (2026-12-08)
- Copyright and license: Copyright GitHub, Inc. MIT. The skill frontmatter says `license: MIT`. No separate file-level copyright header.
- Local skill: `.agents/skills/wf-docs-impact/SKILL.md`
- Imported files: none. `docs_drift.py` was not copied.
- Nature: consulted reference. The local skill uses the general method of a read-only, evidence-based comparison and a four-level reader-impact scale labeled P0 through P3. The severity sentences were written for this repository. They are not a copy of the upstream rubric. If a later edit reproduces that rubric's wording, that wording remains MIT material and must keep the GitHub copyright and permission notice.
- Modifications: the local skill is limited to one merged product pull request or a stated manual scope, uses the documentation map in `AGENTS.md`, and does not update files.

## Paperclip, release notes

- Upstream repository: <https://github.com/paperclipai/paperclip>
- Original path: `.agents/skills/release-changelog/SKILL.md`
- Path commit: `890ab9acfe8c7cc5518a74d9f67d522626832bc7` (2026-08-25)
- Inspection HEAD: `0c78205b23744a2b168d65f0c74f01d48b645625` (2026-12-09)
- Copyright and license: Copyright (c) 2025 Paperclip AI. MIT. No file-level copyright header.
- Local skill: `.agents/skills/wf-release-note/SKILL.md`
- Imported files: none.
- Nature: consulted reference. The local skill uses the general method of separating user-facing changes from internal work and of checking for a verified breaking change. The procedure was written from `doc-infrastructure/templates/release-note.mdx` and the local documentation guides. Paperclip versioning, release branches, contributor lists, and API steps were not copied. Any later wording taken from the Paperclip skill stays under the Paperclip MIT notice.
- Modifications: one merged product pull request, a no-release-note outcome, and no publication.

## Pulumi, scaffolding

- Upstream repository: <https://github.com/pulumi/docs>
- Original path: `.claude/commands/new-doc/` (`SKILL.md`, `references/`, `scripts/list-directories.sh`)
- Path commit: `8c0e4dbe0b00472cb4887bb7d232bf6957304523` (2026-09-18)
- Inspection HEAD: `6a0b9abaf125e8073cfc56f40440e7080468df13` (2026-12-09)
- Copyright and license: Apache License 2.0. No file-level copyright header. This inspection did not find a NOTICE file for that skill path.
- Local skill: `.agents/skills/wf-docs-scaffold/SKILL.md`
- Imported files: none. The Hugo references and `list-directories.sh` were not copied.
- Nature: consulted reference. The local skill uses the general method of searching for an existing page, collecting metadata, and stopping at a stub. The instructions were written from this repository's content model, templates, `create_doc_page` command, and `fern/docs.yml`. Any later wording taken from the Pulumi files keeps the Apache-2.0 notice and a statement of the change.
- Modifications: Fern pages, published site paths, and no Hugo menu metadata.

## Pulumi, review

- Upstream repository: <https://github.com/pulumi/docs>
- Original path: `.claude/commands/docs-review/` (`SKILL.md`, `references/`, `scripts/`)
- Path commit: `fc0a3824a7fbeccff1851e6cf60c6d96282a659a` (2026-12-09)
- Inspection HEAD: `6a0b9abaf125e8073cfc56f40440e7080468df13` (2026-12-09)
- Copyright and license: Apache License 2.0. No file-level copyright header. This inspection did not find a NOTICE file for that skill path.
- Local skill: `.agents/skills/wf-docs-review/SKILL.md`
- Imported files: none. The reference files and scripts were not copied.
- Nature: consulted reference. The local skill uses the general method of checking claims against evidence and separating a factual mismatch from an editorial comment. The instructions were written from this repository's accuracy, style, terminology, and Fern guides. Pulumi's comment format, triage, and scripts were not copied. Any later wording taken from those files keeps the Apache-2.0 notice and a statement of the change.
- Modifications: read-only review of the surfaces affected by an approved documentation change, including files that are not MDX.

## NVIDIA Dynamo, authoring

- Upstream repository: <https://github.com/ai-dynamo/dynamo>
- Original path: `skills/dynamo-docs/SKILL.md`. The path `.agents/skills/dynamo-docs` is a symlink to `../skills`.
- Path commit: `9bf3795af84c67264774b9936126a798befa0590` (2026-12-02)
- Inspection HEAD: `b8b3976cc547093e2be02aadccb0f99b2aab1715` (2026-12-09)
- Copyright and license: the Dynamo repository license is Apache License 2.0. The skill frontmatter says `license: Apache-2.0`. The skill body is also marked `SPDX-License-Identifier: CC-BY-4.0` and Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. Both marks are recorded. The DeepSeek MIT notice in the Dynamo `LICENSE` file covers unrelated test data and does not apply to this skill.
- Local skill: `.agents/skills/wf-docs-author/SKILL.md`
- Imported files: none.
- Nature: consulted reference. The local skill uses the general method of adding a page, updating a page, maintaining navigation and links, and validating. Its instructions were written from this repository's guides and templates. Dynamo's style rules, SPDX header requirements, navigation grammar, recipe catalog, and debugging table were not copied. The NVIDIA CC-BY header was not added to the local skill or to Python RAG Service documentation pages. If a later edit includes distinctive Dynamo expression, that portion keeps the NVIDIA copyright and both the Apache-2.0 and CC-BY-4.0 marks.
- Modifications: three stopping modes (update, outline, and draft) and this repository's paths, templates, and generated-file rules.

## Aspire, workflow reference

- Upstream repository: <https://github.com/microsoft/aspire>
- Original path: `.github/workflows/pr-docs-check.md`
- Path commit: `4553f4a6307a9bda7688b047c072f3a4966c366c` (2026-12-08)
- Inspection HEAD: `83336683b73e3c0db6f86883fee351282a7b4d14` (2026-12-09)
- License: not verified. No `LICENSE`, `LICENSE.md`, `LICENSE.txt`, or `COPYING` file was present at the repository root during inspection.
- Imported files: none. The workflow was not copied and is not implemented in this phase.
- Nature: not reused. Verify the license before any Phase 2 reuse of that text.
