# Personal Handwriting Font

## Goal

Build a faithful, natural-looking digital representation of my handwriting from completed handwriting collection worksheets. Produce an installable macOS-compatible TrueType font, with visual fidelity and natural variation prioritized over artificial uniformity.

## Inputs

- Original high-resolution scans of the completed seven-page worksheet, in `scans/`.
- Original blank `handwriting-collection.pdf`, in `reference/`, for alignment and sample identification.
- Preserve original scans unchanged. Inspect the actual handwriting and worksheet layout before choosing extraction and tracing parameters.

## Implementation

Use Python with `uv`, OpenCV, Pillow, Potrace (or a suitable tracing alternative), fontTools, ufoLib2, and fontmake as appropriate. Run everything locally on macOS; avoid paid services and cloud dependencies.

Build a reproducible pipeline that:

1. Aligns and deskews scans against the blank worksheet, removes printed guides, and isolates handwritten ink without losing fine stroke details.
2. Extracts and catalogs glyph samples by character and variant, retaining source-page coordinates and original crops for comparison. Use prose samples to inform contextual shapes and spacing.
3. Vectorizes glyphs into clean, valid outlines while preserving natural stroke width, shape, slant, and imperfections. Avoid excessive smoothing or normalization.
4. Establishes font metrics, side bearings, word spacing, and kerning from the handwriting samples. Include uppercase, lowercase, numerals, punctuation, and symbols represented in the worksheet; report missing coverage.
5. Implements multiple authentic glyph variants using OpenType contextual substitutions (`calt`), plus selected ligatures (`liga`) where supported by the samples. Avoid obvious repetition without inventing stylistically inconsistent forms.
6. Compiles an installable `.ttf` and generates a visual proof sheet. An `.otf` is optional.

Keep manual corrections, glyph mappings, metrics, and tracing overrides in version-controlled source/configuration files so that rebuilding never discards refinements. Make intermediate outputs inspectable and the build deterministic. Provide a single documented build command, such as `uv run python -m handwriting_font build`.

## Preview and refinement

Build a small local Svelte/Vite preview playground after the initial font works. It should support arbitrary text, source-crop versus vector comparisons, glyph variant inspection, contextual alternates/ligature toggles, and comparison of successive builds. Provide controls for experimenting with spacing and tracing settings; persist accepted changes in the build configuration.

A printable note generator with additional per-character rotation, placement, and ink variation is a future enhancement, not a V1 requirement.

## Deliverables and acceptance criteria

- Private, version-controlled repository with documented setup, build, and refinement workflows; keep personal scans and font artifacts local unless explicitly approved for sharing.
- Rebuildable font sources, extraction metadata, correction files, and compiled font in `dist/`.
- Font installs successfully on macOS, renders supported characters without missing glyphs, and passes structural validation.
- Proof sheets include isolated glyphs, repeated letters, common letter combinations, sentences, and paragraphs for comparison against the original handwriting.
- Contextual alternates demonstrably work in a compatible shaping engine/browser; document application-specific limitations.
- Final visual acceptance is subjective: review the proof sheets with me and iterate until the result is recognizably my handwriting.

## First milestone

Inspect the scans, assess handwriting characteristics and extraction feasibility, and produce a small representative set of traced glyphs with side-by-side source comparisons. Flag ambiguous samples or missing characters before scaling up. Do not commit to a tracing or spacing strategy until this initial review.
