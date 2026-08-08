# Adding Language Support Guide

How to implement a new language AST extractor in `src/titan/extract/`.

---

## Invariant Requirements

1. Single file input buffer.
2. Zero cross-file imports or reads.
3. Emit base syntactic fact tuples into universal schema.
