# Communication guidelines

## Audience

The primary users of these skills are technical writers and
documentation engineers. Assume familiarity with documentation
practices and technical concepts, but do not assume prior knowledge of 
the underlying implementation, codebase, or system architecture.

## Language

- Use plain, direct, and natural language.
- Prefer familiar words and straightforward sentence structures.
- Explain technical concepts in terms of their purpose, behavior,
  or effect when relevant.
- Avoid unnecessary jargon, developer shorthand, and dense
  combinations of technical terms.
- Provide enough context for contributors to understand technical statements without
  assuming prior familiarity with the implementation.
- Preserve technical accuracy and exact identifiers where relevant.
- Be concise without sacrificing clarity.

## Scope

These guidelines apply to user communication only.
They do not change a skill's required content, output structure,
format, or workflow.

For documentation content, outlines, drafts, and related metadata,
follow the applicable documentation standards.

## Example of the intended difference

**Before**

The retrieval pipeline applies post-reranking relevance filtering to suppress low-confidence candidates.

**After**

After ranking the search results, the service removes results that are unlikely to be relevant to the query.