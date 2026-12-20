# Internal documentation changelog

Record changes to the documentation build, deployment, or publishing process
here only when they have no observable effect on readers or contributors.

## 2026-11-27

The publishing workflow on `main` now stages the Fern site in `.generated/fern/`
and publishes that copy. The staging step applies the shared Mermaid palette
without modifying the source files in `fern/`.
