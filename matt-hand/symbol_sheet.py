# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["pymupdf==1.26.7"]
# ///
"""Generate the optional print-and-scan symbol worksheet."""
from pathlib import Path

import pymupdf as pdf

MARKS = [(28, 28), (584, 28), (28, 764), (584, 764)]
CELLS = {}
for number in range(1, 25):
    row, column = divmod(number - 1, 4)
    x, y = 42 + 134 * column, 162 + 94 * row
    CELLS[number] = (x + 12, y + 21, x + 112, y + 73)


def write_sheet(path):
    with pdf.open() as doc:
        page = doc.new_page(width=612, height=792)
        ink = (.15, .23, .32)
        guide = (.72, .76, .80)
        for x, y in MARKS:
            page.draw_line((x - 3, y), (x + 3, y), color=ink, width=.6)
            page.draw_line((x, y - 3), (x, y + 3), color=ink, width=.6)
        page.insert_text((42, 78), "Handwriting collection / Symbols", fontsize=24, fontname="hebo", color=ink)
        for y, text in [
            (105, "Draw one symbol per numbered box. Use the side ticks as a height guide."),
            (121, "Try a heart, smile, star or arrows, or draw your own. Leave unused boxes blank."),
            (137, "Record each box number and its Unicode character separately."),
            (735, "Print on US Letter at actual size (100%). Scan in color at 600 dpi with all four crosses visible."),
        ]:
            page.insert_text((42, y), text, fontsize=11, color=ink)
        for number, (left, top, right, bottom) in CELLS.items():
            page.draw_rect((left - 12, top - 21, right + 12, bottom + 6), color=guide, width=.6)
            page.insert_text((left - 2, top - 8), str(number), fontsize=9, color=ink)
            for y in (top + 18, top + 32):
                page.draw_line((left - 8, y), (left - 4, y), color=guide, width=.6)
                page.draw_line((right + 4, y), (right + 8, y), color=guide, width=.6)
        path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(path, deflate=True, no_new_id=True)


if __name__ == "__main__":
    output = Path(__file__).resolve().parent / "dist/symbol-sheet.pdf"
    write_sheet(output)
    print(output)
