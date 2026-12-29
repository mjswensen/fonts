# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#   "numpy==2.5.5", "opencv-python-headless==5.1.0.95",
#   "pillow==13.0.0", "potracer==0.0.4", "pymupdf==1.26.7",
#   "fonttools==4.69.1", "uharfbuzz==0.57.0", "tomlkit==0.15.3", "shapely==2.1.2",
# ]
# ///
"""Build the full outline inventory and Matt Hand preview font."""
import json
import sys
from collections import defaultdict
from statistics import median
from unicodedata import category
from xml.etree import ElementTree

import cv2
import numpy as np
import uharfbuzz as hb
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from PIL import Image

from proofs import proof
from review import CONFIG, DEFAULT_PROFILE, ROOT, catalog, register, trace_sample
from symbol_sheet import CELLS, MARKS
from variable import compile_variable, VARIABLE

DIST = ROOT / "dist"
OUT = DIST / "sources"
FONT = DIST / "MattHand-Regular.ttf"
METRICS = CONFIG["metrics"]
SCALE = 10
UPM = METRICS["em"] * SCALE


def sources():
    worksheet_chars = set()
    for entry, gray in catalog(OUT, full=True):
        worksheet_chars.add(entry["char"])
        yield entry, gray
    with Image.open(ROOT / "scans/page-05.png") as scan:
        for chars, boxes in CONFIG["ligatures"].items():
            for variant, box in enumerate(boxes, 1):
                name = f"{chars}-{variant}"
                crop = scan.crop(box)
                crop.save(OUT / f"{name}.png")
                yield dict(page=5, char=chars, variant=variant, box=box, sample=name,
                            selected_svg=f"{name}-{DEFAULT_PROFILE}.svg"), np.asarray(crop.convert("L"))
    yield from symbol_sources(worksheet_chars)


def symbol_sources(worksheet_chars):
    pages = defaultdict(list)
    for char, settings in CONFIG.get("symbols", {}).items():
        if len(char) != 1 or not (char.isprintable() or category(char) == "Co") or char.isspace():
            raise ValueError(f"Expected one printable Unicode character for symbol: {char!r}")
        if char in worksheet_chars:
            raise ValueError(f"Symbol {char!r} already has worksheet samples")
        page = settings["page"]
        if type(page) is not int or page < 1:
            raise ValueError(f"Invalid scan page for symbol {char!r}: {page!r}")
        if ("cells" in settings) == ("boxes" in settings):
            raise ValueError(f"Specify cells or boxes for symbol {char!r}")
        regions = settings.get("cells", settings.get("boxes"))
        if not regions:
            raise ValueError(f"No samples configured for symbol {char!r}")
        pages[page].append((char, regions, "cells" in settings))

    for page, symbols in pages.items():
        with Image.open(ROOT / f"scans/page-{page:02}.png") as scan:
            transform = register(scan, MARKS) if any(grid for _, _, grid in symbols) else None
            for char, regions, grid in symbols:
                for variant, region in enumerate(regions, 1):
                    name = f"U{ord(char):04X}-{variant}"
                    if grid:
                        if type(region) is not int or region not in CELLS:
                            raise ValueError(f"Invalid worksheet cell for {name}: {region!r}")
                        left, top, right, bottom = CELLS[region]
                        corners = np.float32([[(left, top), (right, top), (left, bottom), (right, bottom)]])
                        bounds = cv2.perspectiveTransform(corners, transform)[0]
                        box = np.rint([*bounds.min(axis=0), *bounds.max(axis=0)]).astype(int).tolist()
                    else:
                        box = region
                    if len(box) != 4 or any(type(value) is not int for value in box):
                        raise ValueError(f"Expected four scan pixel coordinates for {name}")
                    left, top, right, bottom = box
                    if not (0 <= left < right <= scan.width and 0 <= top < bottom <= scan.height):
                        raise ValueError(f"Crop outside scan for {name}: {box}")
                    crop = scan.crop(box)
                    crop.save(OUT / f"{name}.png")
                    entry = dict(page=page, char=char, variant=variant, box=box, sample=name,
                                 symbol=True, selected_svg=f"{name}-{DEFAULT_PROFILE}.svg")
                    yield entry, np.asarray(crop.convert("L"))


def extract():
    OUT.mkdir(parents=True, exist_ok=True)
    entries = []
    for entry, gray in sources():
        try:
            svg = trace_sample(entry, gray)
        except ValueError as error:
            raise ValueError(f'{entry["sample"]} on scan page {entry["page"]}: {error}') from error
        (OUT / entry["selected_svg"]).write_text(svg)
        entries.append(entry)
    return entries


def outline(entry, source):
    pen = RecordingPen()
    path = ElementTree.parse(source / entry["selected_svg"]).getroot()[0]
    parse_path(path.attrib["d"], pen)
    bounds = BoundsPen(None)
    pen.replay(bounds)
    entry["ink_bounds"] = list(bounds.bounds)
    x, y, r, b = bounds.bounds
    left, top, right, bottom = entry["box"]
    if y <= 0 or b >= bottom-top or x >= r or (entry.get("symbol") and (x <= 0 or r >= right-left)):
        raise ValueError(f'Check crop: {entry["sample"]}')
    return pen


def placement(char, entry, typical):
    x, y, r, b = entry["ink_bounds"]
    bearing = CONFIG["bearings"].get(char, METRICS["bearing"])
    drop = CONFIG["drop"].get(char, 0)
    if entry.get("symbol"):
        drop = CONFIG["drop"].get(char, (b-y)/2-45)
    elif char in "\"'`^°*":
        drop = b-y-98
    elif char in "-–—~+=<>":
        drop = (b-y)/2-38
    elif char in "[](){}|$":
        drop = (b-y)/2-42
    # Dampen free placement within each box, retaining a little baseline motion.
    drop += (b-typical)*METRICS["baseline_variation"]
    entry["baseline"] = round(b-drop, 3)
    entry["advance"] = round((r-x+2*bearing)*SCALE)
    return (SCALE, 0, 0, -SCALE, SCALE*(bearing-x), SCALE*entry["baseline"])


def glyphs(entries, source):
    groups = defaultdict(list)
    for entry in entries:
        groups[entry["char"]].append(entry)
    pen = TTGlyphPen(None)
    pen.moveTo((60, 0))
    for point in [(60, 900), (660, 900), (660, 0)]:
        pen.lineTo(point)
    pen.closePath()
    shapes = {".notdef": pen.glyph(), "space": TTGlyphPen(None).glyph()}
    metrics = {".notdef": (720, 60), "space": (METRICS["space"]*SCALE, 0)}
    cmap = {32: "space", 160: "space"}
    names = defaultdict(list)
    for char, rows in groups.items():
        first = CONFIG["preferred"].get(char, 1)
        rows.sort(key=lambda e: e["variant"] != first)
        pens = [outline(row, source) for row in rows]
        typical = median(row["ink_bounds"][3] for row in rows)
        if len(char) == 1:
            codepoint = ord(char)
            prefix = "uni" if codepoint <= 0xFFFF else "u"
            cmap[codepoint] = base = f"{prefix}{codepoint:04X}"
        else:
            base = "_".join(char)
        for i, (row, path) in enumerate(zip(rows, pens)):
            name = base if i == 0 else f"{base}.alt{i}"
            names[char].append(name)
            row["glyph"] = name
            pen = TTGlyphPen(None)
            path.replay(TransformPen(Cu2QuPen(pen, max_err=0.8), placement(char, row, typical)))
            glyph = pen.glyph()
            shapes[name] = glyph
            metrics[name] = row["advance"], min(x for x, y in glyph.coordinates)
    return shapes, metrics, cmap, names


def features(names):
    lines = ["languagesystem DFLT dflt;", "languagesystem latn dflt;", "feature liga {"]
    for pair in CONFIG["ligatures"]:
        a, b = pair
        lines.append(f"sub {names[a][0]} {names[b][0]} by {names[pair][0]};")
    lines += ["} liga;", "feature calt {"]
    # A single left-to-right contextual lookup sees the already substituted
    # preceding form. Cycle within each inventory, including across case changes.
    counts = sorted({len(forms) for forms in names.values()})
    for count in counts:
        sets = [forms for forms in names.values() if len(forms) == count]
        for i, column in enumerate(zip(*sets)):
            lines.append(f"@v{count}_{i} = [{' '.join(column)}];")
    for count in counts:
        for previous in counts:
            for i in range(previous):
                target = (i+1) % count
                if target:
                    lines.append(f"sub @v{previous}_{i} @v{count}_0' by @v{count}_{target};")
                # Advance by an extra step across a word boundary, so a word
                # repeated in the same shaping run can start on a new form.
                target = (i+2) % count
                if target:
                    lines.append(f"sub @v{previous}_{i} space @v{count}_0' by @v{count}_{target};")
    lines += ["} calt;", "feature kern {"]
    for (a, b), value in CONFIG["kerning"].items():
        lines.append(f"pos [{' '.join(names[a])}] [{' '.join(names[b])}] {value*SCALE};")
    lines.append("} kern;")
    return "\n".join(lines)


def compile_font(entries, destination=DIST):
    source = destination / "sources"
    shapes, metrics, cmap, names = glyphs(entries, source)
    fb = FontBuilder(UPM, isTTF=True)
    fb.font.recalcTimestamp = False
    fb.font["head"].created = fb.font["head"].modified = 3850070400
    fb.setupGlyphOrder(list(shapes))
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(shapes)
    fb.setupHorizontalMetrics(metrics)
    ascent = max(1300, max(g.yMax for g in shapes.values() if g.numberOfContours))
    descent = min(-650, min(g.yMin for g in shapes.values() if g.numberOfContours))
    fb.setupHorizontalHeader(ascent=ascent, descent=descent)
    fb.setupNameTable(dict(familyName="Matt Hand", styleName="Regular",
                           uniqueFontIdentifier="0.100;MattHand-Regular",
                           fullName="Matt Hand Regular", psName="MattHand-Regular",
                           version="Version 0.100"))
    fb.font["head"].fontRevision = 0.1
    fb.setupOS2(sTypoAscender=ascent, sTypoDescender=descent, usWinAscent=ascent,
                usWinDescent=-descent, sxHeight=550, sCapHeight=950, fsSelection=64)
    fb.setupPost()
    rules = features(names)
    (source / "features.fea").write_text(rules)
    addOpenTypeFeaturesFromString(fb.font, rules)
    fb.save(destination / FONT.name)
    (source / "catalog.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False))


def validate(entries, path=FONT):
    font = hb.Font(hb.Face(path.read_bytes()))

    def shape(text, **options):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, options)
        return [(info.codepoint, pos.x_advance) for info, pos in zip(buf.glyph_infos, buf.glyph_positions)]

    with TTFont(path, checkChecksums=2) as tt:
        tt.ensureDecompiled()
        symbol_counts = defaultdict(int)
        for row in entries:
            if row.get("symbol"):
                symbol_counts[row["char"]] += 1
        assert len(tt.getBestCmap()) == 102 + len(symbol_counts)
        assert len(entries) == 504 + sum(map(len, CONFIG["ligatures"].values())) + sum(symbol_counts.values())
        for row in entries:
            glyph = tt["glyf"][row["glyph"]]
            assert glyph.numberOfContours > 0
            assert glyph.yMin >= tt["hhea"].descent and glyph.yMax <= tt["hhea"].ascent
            if row["variant"] == 1 and len(row["char"]) == 1:
                count = symbol_counts.get(row["char"], 6 if row["page"] < 4 else 4)
                text = row["char"] * count
                ids = {gid for gid, _ in shape(text, liga=False)}
                assert 0 not in ids and len(ids) == len(text), text
                assert len({gid for gid, _ in shape(text, calt=False, liga=False)}) == 1
        for pair in CONFIG["ligatures"]:
            assert len(shape(pair)) == 1 and len(shape(pair, liga=False)) == 2
            assert len(set(shape(pair*2))) == 2
        assert shape("To") != shape("To", kern=False)
    return shape


def build():
    old = FONT.read_bytes() if FONT.exists() else None
    entries = extract()
    compile_font(entries)
    shape = validate(entries)
    proof(ROOT, FONT, shape, UPM, entries)
    compile_variable(DIST, entries, CONFIG.get("weight_offsets", {}))
    if old and old != FONT.read_bytes():
        (DIST / "previous").mkdir(exist_ok=True)
        (DIST / "previous" / FONT.name).write_bytes(old)
    print(f"Validated {FONT} and {DIST / VARIABLE}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--playground"]:
        from studio import request
        print(json.dumps(request(sys.argv[2], json.load(sys.stdin), compile_font, validate)))
    elif sys.argv[1:] == ["--variable"]:
        entries = json.loads((OUT / "catalog.json").read_text())
        compile_variable(DIST, entries, CONFIG.get("weight_offsets", {}))
        validate(entries, DIST / VARIABLE)
        print(f"Validated {DIST / VARIABLE}")
    else:
        build()
