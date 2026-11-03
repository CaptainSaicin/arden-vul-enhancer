# Validation for Arden Vul Enhancer v1.1.1

## v1.1.1: Resaved/optimized PDF bookmark stability

- Fix: construct bookmark labels from text **captured during successful page
  validation**, not from a second extraction performed later. Exact input
  matches also cache the once-verified original text before editing begins.
- Retains strict original-page geometry, glyph hash, and reference-text checks.
  Revised books are **not** silently accepted; every outline title derived from
  source text is validated against the reference text SHA-256 before use.
- Regressions: 22 tests passed including four new tests covering an extractor
  that changes on repeated reads, exact-source extraction, and rejection of a
  missing required text line.
- Full-book test: created a valid PDF with bytes different from the reference
  (by appending an inert PDF comment) but the same original 1,122 pages. The
  non-exact compatibility path verified every page, captured 110 title-source
  pages in one pass, and successfully reconstructed all 3,929 outline entries.
  This test does not establish compatibility with a third-party `v2_Opt` PDF,
  which was not supplied for testing.


## Clickable maps (new in v1.1.0)

The updated map workflow has been tested against the supplied **1,122-page Complete PDF** and both supplied **48-page** blue and black maps booklets. The app supports three independent options: navigation, GM highlights, and an optional maps volume. The user's map art and the main book remain external to the application download.

- The map volume is added after the main book and optional GM color key. The book's first 1,122 pages retain their original page numbers.
- Each appended page has the book's **612-point width**; the page height is calculated from its original dimensions, preserving the original map aspect ratio.
- The source artwork is embedded as PDF page content, **not rasterized** into screenshots.
- The placement database is adapted from avlink's 2,897 manual map rectangles on 32 keyed pages. The tool resolves **2,847** of these to verified, reviewed room destinations; the other 50 are mainly teleporter markers and other labels without corresponding keyed descriptions. These are not assigned invented targets.
- Link rectangles are outlined in amber and use PDF `/XYZ` destinations with **null horizontal coordinates and null zoom**, so a compliant PDF viewer scrolls vertically to the description without forcing the page to the left.
- The original navigation remains intact in the maps-only mode. When the enhanced navigation is selected, the new map bookmark hierarchy is incorporated into the reviewed outline.
- Maps from **The Thicket** onward are appended even though avlink's manual rectangle table does not include placements on those additional maps. They do not receive room-level rectangles unless a verifiable location and placement are available.

The automated test suite uses synthetic maps to check the entire 48-page append, exact page widths and aspect ratios, click action syntax, placement scaling, destination matching, invalid-source handling, persistence after saving, and original outline preservation. The app's own saved-output verification checks page count, map-link counts, and appended widths before publishing.

## Existing book enhancements

The original three update modes were exercised against the supported original **1,122-page Arden Vul Complete PDF**. Highlights and the both-mode run included a color-key page.

| Mode | Output pages | Added hyperlinks | Total bookmarks | Added highlights |
| --- | ---: | ---: | ---: | ---: |
| Navigation only | 1,122 | 44,338 | 3,929 | 0 |
| Highlights only | 1,123 | 0 | 3,670 | 19,890 |
| Both | 1,123 | 44,338 | 3,930 | 19,890 |

The highlights are **3,887 red**, **1,018 blue**, **11,455 yellow**, and **3,530 green**. These counts represent highlight annotations, which can cover more than one line.

For the three original modes, all **1,122 original pages** were checked for unchanged text, page content streams, and geometry, and the original input checksum was unchanged.

## Automated regression tests

**22 synthetic tests passed** locally. They cover all original editing modes, compatibility checks, cancellation, refusal to overwrite, and the new map-linking scenarios. Run them from the project folder:

```bash
python -m unittest discover -s tests -v
python -m arden_vul_enhancer --self-check
```

The self-check verifies the editing patch, original update counts, and avlink placement-table integrity. No commercial book or map PDF is needed to run these checks.

## Desktop packaging

The v1.0 desktop application was built and inspected on Linux with PyInstaller. This source release includes a GitHub Actions workflow to build Windows, Intel Mac, Apple-silicon Mac, and Linux desktop packages; those platform-specific packages must be built on their respective runners and tested on the target systems. Windows and macOS native builds have **not** been executed in this development environment. Their executables are not included in the source ZIP.

No commercial PDF, adventure prose, private source path, or source document checksum is included in the repository or required by its build process.

## Optional linked maps (version 1.1.0)

Using the user-provided original Complete PDF, the 48-page blue booklet and
48-page black booklet were each appended separately in maps-only mode and
saved. Both outputs were reopened to check page counts, map page widths,
bookmarks, and link counts:

| Source maps | Total output pages | Appended pages | Clickable map rectangles | Linked map pages |
| --- | ---: | ---: | ---: | ---: |
| Blue maps | 1,170 | 48 | 2,825 | 32 |
| Black maps | 1,170 | 48 | 2,825 | 32 |

The content of each appended page is preserved with `show_pdf_page` and scaled
uniformly to the main document's 612-point page width; heights vary with the
source page aspect ratios. Clicking a map rectangle uses a GoTo `/XYZ` action
with a `null` horizontal coordinate and `null` zoom, to preserve the viewer's
horizontal scroll and magnification when supported. The exact saved annotation
objects were inspected on representative pages from both color schemes.

The link placement reference is based on avlink's reviewed keyed-room labels.
Its dataset covers 32 of the 48 map pages, with 2,825 successfully linked
rectangles per edition. The other maps, including Thicket and New Forest
supplemental sheets, have no reviewed room-box coordinates or corresponding
keyed-room descriptions in the supported Complete PDF. These pages remain
present and bookmarked; the application does not fabricate room links.

Unit tests independently exercise proportional scaling, clickable area boxes,
source-outline preservation and the `/XYZ null` action using synthetic PDFs.
Performance and behavior may vary between external PDF viewers. Full
navigation-plus-maps on the complete book is more demanding than maps-only;
confirmation of each selected option combination should be performed on the
user's own machine before treating it as comprehensively validated.
