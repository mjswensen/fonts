"""Compile the approved weight range without changing Regular or its advances."""
from io import BytesIO

import pymupdf as pdf
import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation

from masters import masters

REGULAR = "MattHand-Regular.ttf"
VARIABLE = "MattHand-Variable.ttf"
STYLES = {300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold"}


def compile_variable(folder, entries, overrides, *, proof=True):
    records = masters(folder, entries, overrides)
    with TTFont(folder / REGULAR, recalcTimestamp=False) as font:
        fb = FontBuilder(font=font)
        fb.setupNameTable(dict(familyName="Matt Hand Variable", styleName="Regular",
                               uniqueFontIdentifier="0.200;MattHandVariable-Regular",
                               fullName="Matt Hand Variable Regular", psName="MattHandVariable-Regular",
                               version="Version 0.200", variationsPostScriptNamePrefix="MattHandVariable"))
        font["head"].fontRevision = 0.2
        fb.setupFvar([("wght", 300, 400, 600, "Weight")], [
            dict(location={"wght": w}, stylename=name, postscriptfontname=f"MattHandVariable-{name}")
            for w, name in STYLES.items()
        ])
        fb.setupStat([dict(tag="wght", name="Weight", values=[
            dict(value=w, name=name, flags=2 if w == 400 else 0) for w, name in STYLES.items()
        ])])
        variations = {}
        top, bottom = font["hhea"].ascent, font["hhea"].descent
        for name, record in records.items():
            variations[name] = []
            points = font["glyf"][name].coordinates
            for weight, region in [("300", (-1, -1, 0)), ("600", (0, 1, 1))]:
                deltas = [tuple(pair) for pair in record["deltas"][weight]]
                if len(deltas) != len(points) or not any(dx or dy for dx, dy in deltas):
                    raise ValueError(f"Check weight fit: {name} at {weight}")
                # Four unmoved phantom points keep glyph origins and advances stable.
                variations[name].append(TupleVariation({"wght": region}, deltas + [(0, 0)]*4))
                ys = [y+dy for (_, y), (_, dy) in zip(points, deltas)]
                top, bottom = max(top, max(ys)), min(bottom, min(ys))
        fb.setupGvar(variations)
        font["hhea"].ascent = font["OS/2"].sTypoAscender = font["OS/2"].usWinAscent = top
        font["hhea"].descent = font["OS/2"].sTypoDescender = bottom
        font["OS/2"].usWinDescent = -bottom
        buffer = BytesIO()
        fb.save(buffer)
    data = buffer.getvalue()
    symbols = [row["char"] for row in entries if row.get("symbol") and row["variant"] == 1]
    check(folder, data, records, symbols)
    if proof:
        weight_proof(folder, data, symbols)
    target = folder / VARIABLE
    if target.exists() and target.read_bytes() != data:
        (folder / "previous").mkdir(exist_ok=True)
        (folder / "previous" / VARIABLE).write_bytes(target.read_bytes())
    target.write_bytes(data)
    return data


def run(font, text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf)
    return [(i.codepoint, p.x_advance) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


def check(folder, data, records, symbols):
    with TTFont(folder / REGULAR) as regular, TTFont(BytesIO(data), checkChecksums=2) as vf:
        vf.ensureDecompiled()
        for tag in ("glyf", "hmtx", "cmap", "GSUB", "GPOS"):
            if vf.reader[tag] != regular.reader[tag]:
                raise ValueError(f"Regular {tag} changed")
        for name in records:
            if len(vf["gvar"].variations[name]) != 2:
                raise ValueError(f"Missing weight master: {name}")
    sample = " ".join(["To the coffee shop! 8888 eeeeee", *symbols])
    ref = run(hb.Font(hb.Face((folder / REGULAR).read_bytes())), sample)
    font = hb.Font(hb.Face(data))
    for weight in (300, 345, 400, 435, 500, 555, 600):
        font.set_variations({"wght": weight})
        if run(font, sample) != ref:
            raise ValueError(f"Shaping changed at {weight}")


def weight_proof(folder, data, symbols):
    """Shape and draw the actual variable font, including alternates and kerning."""
    face = hb.Face(data)
    font = hb.Font(face)
    sections = [
        ("Reading sizes", [(12, "A little coffee, a good book, and a quiet afternoon."),
                           (16, "The quick brown fox jumps over the lazy dog."),
                           (24, "the letter   ff   coffee   8888   &&")]),
        ("Character set", [(19, "abcdefghijklmnopqrstuvwxyz"),
                           (19, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
                           (17, "0123456789   $5.00   7:30   % # @ & !?"),
                           (17, "€£¢°   '\"`   ()[]{}   /\\   -–—   +=*_<>|~^   ,.:;")]),
    ]
    symbol_lines = [(24, "  ".join(symbols[i:i+12])) for i in range(0, len(symbols), 12)]
    for i in range(0, len(symbol_lines), 4):
        sections.append(("Hand-drawn symbols", symbol_lines[i:i+4]))
    with pdf.open() as doc:
        for section, lines in sections:
            width = max(650, *(110 + sum(a for _, a in run(font, text))*size/face.upem
                               for size, text in lines))
            page = doc.new_page(width=width, height=820)
            page.insert_text((34, 48), f"Matt Hand Variable   /   {section}", fontsize=23)
            page.insert_text((34, 72), "Continuous weight 300-600    /    Contextual alternates, kerning and ligatures enabled")
            for i, (weight, style) in enumerate(STYLES.items()):
                font.set_variations({"wght": weight})
                top = 95 + i*177
                if weight == 400:
                    page.draw_rect((28, top, width-28, top+177), color=None, fill=(.92, .96, .95))
                page.draw_line((28, top), (width-28, top), color=(.8, .84, .86))
                page.insert_text((38, top+24), f"{weight}    {style}", fontname="hebo", fontsize=12)
                for j, (size, text) in enumerate(lines):
                    y = top + 58 + j*(42 if len(lines) == 3 else 32)
                    page.insert_text((38, y), f"{size} pt", fontsize=9)
                    pen = SVGPathPen(None)
                    x = 0
                    for gid, advance in run(font, text):
                        if not gid:
                            raise ValueError(f"Missing glyph: {text}")
                        font.draw_glyph_with_pen(gid, TransformPen(pen, (1, 0, 0, 1, x, 0)))
                        x += advance
                    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{x+100}" height="2400">'
                           f'<path transform="translate(50,1600) scale(1,-1)" d="{pen.getCommands()}"/></svg>')
                    scale = size/face.upem
                    rect = pdf.Rect(78-50*scale, y-1600*scale, 78+(x+50)*scale, y+800*scale)
                    with pdf.open("svg", svg.encode()) as image, pdf.open("pdf", image.convert_to_pdf()) as vector:
                        page.show_pdf_page(rect, vector, 0)
        doc.save(folder / "weights.pdf", deflate=True, no_new_id=True)
