# Changelog

## Unreleased

- Optional pastel highlight colors (app checkbox or `--pastel`). The standard
  colors remain the default.

## 1.1.1 (2026-11-03)

- Fixed the potential ``An original text line is missing, changed, or moved``
  failure after successful input-PDF compatibility checking, particularly for
  alternate-byte (optimized, metadata-edited, or separately watermarked) copies.
  Original text for generated bookmark titles is now captured during the same
  extraction used for compatibility verification and reused from memory.
- Kept strict geometry and reference-text checks; changed editions are still
  refused rather than applying links or highlights at incorrect coordinates.
- Made the command-line compatibility check validate bookmark text as well.
- Added four regression tests, bringing the suite to 22 tests.
- Verified the non-exact compatibility path and all 3,929 generated bookmark
  entries using a byte-different but layout-identical 1,122-page input file.
- No change to map placements, link coordinates, or highlight data since 1.1.0.

## 1.1.0 (2026-11-03)

- Optional blue or black maps volume appended to the Complete book.
- Fixed-width, aspect-ratio-preserving map pages with clickable room rectangles.
