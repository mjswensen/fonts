# Matt Hand — Variable 0.200 and Regular 0.100

With [uv](https://docs.astral.sh/uv/) installed, run from `matt-hand/`:

```sh
uv run --python 3.13 build.py
```

Open `dist/weights.pdf` for the variable font and `dist/proof.pdf` for
Regular. The latter compares a page 6 sentence with shaped type,
shows 12–20 pt reading samples, and switches alternates and ligatures off
and on. Both proofs include the hand-drawn symbols; `dist/atlas.pdf`
pairs every crop with its vector. On macOS, open
`dist/MattHand-Variable.ttf` in Font Book, validate and install it, then
try **Matt Hand Variable** in an editor with variable-type controls. The
original `dist/MattHand-Regular.ttf` installs as **Matt Hand**. Tested on Linux;
Font Book installation and Core Text rendering still need a Mac check.

## GitHub releases

Each push to `main` builds and validates Matt Hand in GitHub Actions, then
publishes `MattHand-Variable.ttf` and `MattHand-Variable.ttf.sha256` in a
[GitHub release](https://github.com/mjswensen/fonts/releases). Tags use
`matt-hand-build-<run number>`, so new builds can ship without changing the
font's embedded version. Rerunning the same workflow run keeps its tag and
leaves a published release intact.

To ship a build through Homebrew, update the build number and the published
TTF checksum in [`Casks/font-matt-hand.rb`](../Casks/font-matt-hand.rb).

## Continuous weight

The `wght` axis ranges from Light (300) through Regular (400, default)
and Medium (500) to SemiBold (600). The same 515 forms, kerning, ligatures,
alternates and advances are available at every weight. The variable font
keeps the original `glyf` outlines at 400 and allows additional vertical
room for the heaviest strokes.

The first build fits two compatible endpoint deltas for each outline.
This can take several minutes. `dist/sources/weights.json` caches the fit,
including local correction counts and any endpoint reductions. Builds
reuse unchanged shapes. `uv run --python 3.13 build.py --variable`
regenerates only the variable TTF and weight proof from an existing Regular
and catalog. Use this after editing `[weight_offsets]` in `samples.toml`.
Use a full build for changes to tracing or spacing.

The fitter samples winding, nesting and intersections at 40 positions on
each side of Regular, plus rounded intermediate coordinates. These are
sampled checks, not a guarantee at every rendering size. The weight proof
draws the compiled TTF through HarfBuzz with OpenType features enabled.
To export a static intermediate weight without the playground:

```sh
uv run --python 3.13 ../playground/instance.py dist/MattHand-Variable.ttf 435 dist/MattHand-435.ttf
```

## Coverage and shaping

- 100 worksheet characters: six forms per letter, four per digit or symbol.
  Ordinary and nonbreaking spaces share one advance. Seven more characters
  come from the page 7 doodles: `♡ ☺ ☆ → ← ↑ ↓`. Type or paste those exact
  characters into text set in Matt Hand; no OpenType feature is required.
  No dedicated curly quotes or accented letters; smart punctuation may
  trigger fallback. Use straight quotes when checking coverage.
- `liga` uses two scanned forms each of `th` and `ff` from page 5.
  `calt` cycles through available forms based on preceding glyphs.
  Repetitions can recur, especially in applications that shape one word
  at a time or disable features. `kern` adjusts selected pairs across
  variants. In browser CSS use
  `font-feature-settings: "calt" 1, "liga" 1, "kern" 1` or set each to `0`.
- The build reopens the TTF with fontTools, checks contours and vertical
  bounds, and uses HarfBuzz to check all variant cycles, both ligatures and
  a kerning pair. The proof embeds the font and positions shaped glyphs.

## Optional symbol sheet

The included doodles use crop coordinates in `[symbols]` in `samples.toml`.
To collect more symbols, or to reuse the blank worksheet with another font,
generate the one-page US Letter PDF:

```sh
uv run --python 3.13 symbol_sheet.py
```

Print `dist/symbol-sheet.pdf` at actual size (100%). Draw one symbol per
numbered box, between the height ticks, and leave any unused boxes blank.
Scan the full sheet in color at 600 dpi with all four registration crosses
visible. For Matt Hand, save it as `scans/page-08.png` and add mappings
under the existing `[symbols]` table:

```toml
"☀" = { page = 8, cells = [1] }
"☂" = { page = 8, cells = [2, 3] }
```

Each key is the exact character to type. Use its standard Unicode code
point when there is one; for a custom doodle, choose a stable Private Use
character (for example, U+E000, written as `"\uE000"` in TOML). Multiple
cells for the same character supply variants. For an existing free-form
scan, use `boxes = [[left, top, right, bottom]]` in scan pixels instead.
The build only reads pages and cells referenced in the config, so no
supplemental scan is needed to build the stock font. Rerun the full build
after adding or changing mappings.

## Refinement

Use the [shared playground](../README.md) for interactive previews and
editing. The spacing controls adjust the default bearing (explicit entries
in `[bearings]` take precedence) and space advance. The tracing controls
adjust Gaussian smoothing and edge inset for the selected sample only.
Changes are in scan pixels. A preview recompiles the TTF from cached crops
and outlines. Saving updates `samples.toml`, validates the fonts,
regenerates the PDFs, and keeps the last builds in `dist/previous/`.
After manual changes to the scans or configuration, run the full build
above and reload the playground before editing again.

`dist/sources/catalog.json` links each glyph name to its original PNG,
page and box, SVG, ink bounds and baseline (crop pixels), and advance
(font units, 10 per scan pixel). `features.fea` contains the generated
OpenType rules. Treat `dist/` as disposable, private output.

Edit `samples.toml` and rerun the build. `preferred` chooses a one-based
worksheet sample for the default form. `extra_top` and `extra_bottom` extend
the original crop; `overrides` adjusts the tracing window or settings for
individual sample IDs. Metrics use scan pixels except `baseline_variation`,
the fraction of within-letter vertical drift retained. Word gaps in the
first page 6 sentence are roughly 95–200 px; the starting space advance is
130 px plus adjacent bearings. Compare the proof at actual size before
changing bearings, baseline drops, spacing or kerning.

## First outline review

To reproduce the initial A/B comparison separately:

```sh
uv run --python 3.13 review.py
```

**Approved: profile B for all 12 initial samples.** Its slightly heavier
strokes were preferred for small text. `default_profile` in `samples.toml`
sets the selection; `selected_svg` in the catalog points to each chosen outline.

Open `review/proof.pdf` and compare each original with A and B at normal
size and zoomed in. Cite the letter and variant (`e v3`, for example) in
feedback. The columns use the same magnification. These are solid outlines;
they reproduce shape and weight, not the grain or transparency of the ink.
The boxes imply no baseline, advance width or spacing decision.

`samples.toml` controls the sample selection, crop extension and trial profiles.
Rerun after edits. The current proof layout expects A and B and single-byte
Helvetica labels. Generated files stay local in `review/`:

- `catalog.json`: page, label, one-based variant and original scan crop
  `[left, top, right, bottom]` (pixels from top left, end exclusive).
  `dark_pixels` is a rough interior ink check, not a quality rating.
- `U0065-3.png`, `U0065-3-A.svg`, etc.: untouched crops and corresponding
  vectors in crop coordinates. The catalog identifies the current selection.

## Variable-weight exploration

With the saved profile B build already in `dist/`, run from `matt-hand/`:

```sh
uv run --python 3.13 weight_proof.py
```

Open `review/variable-weight/proof.pdf` (locally ignored). Pages 1–2 show 19
default forms at 64 pt, including `th` and `ff`. Page 3 sets the same words
at 12, 16 and 24 pt with the saved advances, kerning and ligatures. Contextual
alternates are off for the comparison. The 400 column uses the saved Regular
outlines directly. The script only reads the existing TTF and source catalog
and writes the proof.

The trial fits normal offsets to the existing TrueType points, without
changing contour order or on-curve flags. It limits the change in thin ink,
tight counters and narrow openings, and backs off locally where sampled
outlines would cross. The target per-edge offsets are −14 font units for 300
and +28 for 600 (−1.4 and +2.8 source scan pixels); 500 is halfway from 400
to 600. This approved study uses floating-point outlines; the compiled
font fits integer deltas and checks the result after rounding.

## Inspection notes

All seven scans are 5100 × 6600 (600 dpi at Letter size). Four printed
crosses map PDF boxes to each scan without resampling the pen strokes.
The 504 cells on pages 2–4 all show ink: 52 letters × 6 and 48 digits
and symbols × 4. No apparent blanks. Check very faint periods, colons
and apostrophes individually, and keep the three dash lengths distinct.
Curly quotes and accented letters have no dedicated boxes. The seven
unlabeled doodles on page 7 are mapped in `[symbols]`.

The guides are faint enough to separate for these samples. A simple dark
threshold breaks light upstrokes. Both trials admit pale ink, then trim
the edge at 3× resolution before tracing. A is lighter; B smooths and
thickens the strokes. The left tick exclusion is specific to this subset.
Check edge contacts before expanding it: `6 v2` crosses the bottom rule
and required extra crop depth.

The warm-up, sentences and note show small rounded bodies, tall stems,
variable slant, trailing strokes and loose word gaps. Compare the open and
closed `e`, hooked `g`, detached top of `I` and sweeping `M`. Some strokes
touch in running text; review page 5's `tt`, `ff` and `th` before deciding
on joins. Both first rows there appear to read `th he er an in` rather
than the printed `th he in er an`. Page 6 includes wraps and a correction
near the dollar amount. Avoid automatic position-based labels there.
