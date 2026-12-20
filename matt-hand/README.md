# Matt Hand — test font 0.100

With [uv](https://docs.astral.sh/uv/) installed, run from `matt-hand/`:

```sh
uv run --python 3.13 build.py
```

Open `dist/proof.pdf` first. It compares a page 6 sentence with shaped type,
shows 12–20 pt reading samples, and switches alternates and ligatures off
and on. `dist/atlas.pdf` pairs every crop with its vector. On macOS, open
`dist/MattHand-Regular.ttf` in Font Book, validate and install it, then
try **Matt Hand** in a text editor. This build was tested on Linux;
Font Book installation and Core Text rendering still need a Mac check.

## Coverage and shaping

- 100 worksheet characters: six forms per letter, four per digit or symbol.
  Ordinary and nonbreaking spaces share one advance. No dedicated curly
  quotes, accented letters or page 7 doodles; smart punctuation may trigger
  fallback. Use straight quotes when checking coverage.
- `liga` uses two scanned forms each of `th` and `ff` from page 5.
  `calt` cycles through available forms based on preceding glyphs.
  Repetitions can recur, especially in applications that shape one word
  at a time or disable features. `kern` adjusts selected pairs across
  variants. In browser CSS use
  `font-feature-settings: "calt" 1, "liga" 1, "kern" 1` or set each to `0`.
- The build reopens the TTF with fontTools, checks contours and vertical
  bounds, and uses HarfBuzz to check all variant cycles, both ligatures and
  a kerning pair. The proof embeds the font and positions shaped glyphs.

## Refinement

Use the [shared playground](../README.md) for interactive previews and
editing. The spacing controls adjust the default bearing (explicit entries
in `[bearings]` take precedence) and space advance. The tracing controls
adjust Gaussian smoothing and edge inset for the selected sample only.
Changes are in scan pixels. A preview recompiles the TTF from cached crops
and outlines. Saving updates `samples.toml`, validates the new font,
regenerates both PDFs, and keeps the last TTF in `dist/previous/`.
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

## Inspection notes

All seven scans are 5100 × 6600 (600 dpi at Letter size). Four printed
crosses map PDF boxes to each scan without resampling the pen strokes.
The 504 cells on pages 2–4 all show ink: 52 letters × 6 and 48 digits
and symbols × 4. No apparent blanks. Check very faint periods, colons
and apostrophes individually, and keep the three dash lengths distinct.
Curly quotes and accented letters have no dedicated boxes. Page 7 adds
an unlabeled heart, smile, star and four arrows; confirm mappings later.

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
