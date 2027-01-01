# Fonts

Each typeface lives in its own directory. The [playground](playground/) is
a shared local Svelte/Vite app. It discovers built fonts on page load.

## Install with Homebrew

On macOS, install [Matt Hand Variable](matt-hand/) from this repository's tap:

```sh
brew tap mjswensen/fonts https://github.com/mjswensen/fonts.git
brew install --cask mjswensen/fonts/font-matt-hand
```

Use `brew update` and `brew upgrade --cask mjswensen/fonts/font-matt-hand`
when a new version is available in the tap.

## Run locally

Install Node.js 22.12+ and [uv](https://docs.astral.sh/uv/). From this
directory, build [Matt Hand](matt-hand/README.md) once if needed, then start
the playground:

```sh
uv run --python 3.13 matt-hand/build.py
npm ci --prefix playground
npm run dev --prefix playground
```

Open the loopback URL Vite prints. The running dev server supplies the local
font API; `npm run build --prefix playground` only checks the client bundle.
The browser loads the selected project's font and sample images locally.
Typed text and comparison files stay in the browser.

- **Text preview:** type on the page or pick a specimen. Change size, line
  height, alignment and OpenType features. The font picker keeps the text,
  size, leading and feature switches when changing projects.
- **Weight:** the playground reads the `wght` range and named instances from
  variable TTFs. Drag the slider or choose a preset, including in the glyph
  inspector. Compare exposes a second slider for the reference. **Download
  variable** gets the saved variable font. **Export static TTF** uses uv and
  fontTools to freeze the saved font at the selected integer weight, with
  any other axes at their defaults. Changing weight alone requires no save.
- **Compare:** place the same text in two settings. Use the last build, the
  saved build, or a TTF/OTF from disk. Before the first edit, the saved and
  current builds are identical.
- **Glyph inspector:** for editable projects, select a character and variant
  to compare the source crop and outline. Zoom in to check joins and tapers.
- **Refine:** try spacing and trace edits, then inspect the resulting draft
  in either view. **Reset** drops all pending edits. **Save build** persists
  the project's font settings, regenerates proofs, and opens comparison.
  The header download always uses the saved TTF.

## Add another project

Put a `.ttf` in `my-font/dist/` alongside `matt-hand/` and refresh. The
picker uses the directory name and first TTF alphabetically. To customize
these, add `my-font/playground.json`:

```json
{
  "name": "My Font",
  "font": "MyFont-Regular.ttf",
  "variable": "MyFont-Variable.ttf"
}
```

The optional `variable` filename takes precedence when the file exists.
Keep generated files local by adding `dist/` to the project's `.gitignore`.
For comparison, place the previous file at `dist/previous/MyFont-Regular.ttf`.
No Python integration is required for preview, comparison or download.
To collect extra hand-drawn glyphs for a project, use the reusable
[optional symbol sheet](matt-hand/README.md#optional-symbol-sheet).

### Optional editing adapter

Add `"adapter": true` only for projects implementing the local editing
contract. The dev server runs `uv run --python 3.13 build.py --playground
ACTION` in that project's directory with a JSON object on stdin and expects
one JSON response on stdout. See [Matt Hand's adapter](matt-hand/studio.py).

| Action | Input | Output |
| --- | --- | --- |
| `state` | `{}` | `revision`, `entries`, `spacing` (bearing, space), `profile` (sigma, inset), and `overrides` keyed by sample ID |
| `draft` | `revision`, `spacing`, `traces` keyed by sample ID (sigma, inset) | `font` (base64 TTF), `previews` (SVG strings keyed by changed sample ID), updated `entries` for variable fonts |
| `save` | Same as `draft` | Updated state after validation and persistence |

Each entry has `char`, `variant` (one-based), `page`, `sample` and
`selected_svg`. Provide `<sample>.png` and the named SVG in `dist/sources/`.
Use letters, digits, hyphens and underscores in asset stems. This editor
uses Matt Hand's scan-pixel controls; projects with different workflows can
use the plain TTF mode. For variable inspection return the `em` in scan pixels
and each entry's `glyph` (TTF post name), `box`, `ink_bounds` and `baseline`.
