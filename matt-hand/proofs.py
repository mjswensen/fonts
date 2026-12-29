"""Draw HarfBuzz-shaped glyph runs with the embedded TrueType font."""
from io import BytesIO

import pymupdf as pdf
from PIL import Image


def proof(root, font, shape, upm, entries):
    doc = pdf.open()
    blue = (.16, .32, .42)

    def sheet(title):
        page = doc.new_page(width=680, height=860)
        page.insert_font(fontname="Matt", fontfile=str(font))
        page.insert_text((38, 45), title, fontsize=22, fontname="hebo", color=blue)
        page.insert_text((38, 830), f"Matt Hand    /    Regular    /    0.100         +         {page.number+1:02}",
                         fontsize=9, color=blue)
        return page

    def label(y, text):
        page.insert_text((38, y), text, fontsize=10, color=blue)
        page.draw_line((38, y+8), (642, y+8), color=(.8, .85, .87), width=.5)

    def run(y, text, size, *, x=38, **options):
        commands = [f"BT /Matt {size} Tf"]
        for gid, advance in shape(text, **options):
            if not gid:
                raise ValueError(f"Missing character in {text}")
            commands.append(f"1 0 0 1 {x:.3f} {860-y} Tm <{gid:04X}> Tj")
            x += advance*size/upm
        if x+28 > page.rect.width:
            page.set_mediabox(pdf.Rect(0, 0, x+38, 860))
        # Identity-H: the CID is the glyph ID in the embedded, unsubset font.
        stream = doc.get_new_xref()
        doc.update_object(stream, "<<>>")
        doc.update_stream(stream, ("\n".join(commands)+"\nET").encode())
        doc.xref_set_key(page.xref, "Contents", "[" + " ".join(
            f"{ref} 0 R" for ref in [*page.get_contents(), stream]) + "]")

    page = sheet("Handwriting   /   first setting")
    label(84, "Original scan   /   page 6")
    with Image.open(root / "scans/page-06.png") as scan:
        data = BytesIO()
        scan.crop((390, 1100, 4220, 1380)).save(data, format="PNG")
        page.insert_image(pdf.Rect(38, 106, 642, 151), stream=data.getvalue())
    text = "The quick brown fox jumps over the lazy dog."
    label(185, "Matt Hand   /   23 pt")
    run(231, text, 23)
    label(279, "Reading sizes   /   12, 16, 20 pt")
    for y, size in [(315, 12), (354, 16), (401, 20)]:
        run(y, "A little coffee, a good book, and a quiet afternoon.", size)
    label(448, "Continuous setting   /   18 pt")
    for i, line in enumerate([
        "Thanks for everything! I really appreciate your help.",
        "Could you pick up 2 apples, 3 eggs, and a $5 gift?",
        "We'll be there soon (probably around 4:15).",
        "I will meet you at 7:30 on Friday, January 16.",
    ]):
        run(486+31*i, line, 18)
    label(637, "Alternates and ligatures   /   off, then on")
    test = "coffee  letter  hello  the the  8888"
    run(692, test, 25, calt=False, liga=False)
    run(763, test, 25)

    page = sheet("Character set   /   profile B")
    for i, line in enumerate(["abcdefghijklm", "nopqrstuvwxyz", "ABCDEFGHIJKLM",
                              "NOPQRSTUVWXYZ", "0123456789", ".,:;!?'\"-–—()[]{}",
                              "/\\@#&%+$=*_<>|~^`", "€£¢°"]):
        run(111+i*65, " ".join(line), 23, calt=False)
    label(630, "Contextual alternates   /   consecutive repetitions")
    run(686, "aaaaaa  eeeeee  gggggg  iiiiii", 30)
    run(747, "MMMMMM  6666  8888  ????", 27)
    symbols = [row["char"] for row in entries if row.get("symbol") and row["variant"] == 1]
    for start in range(0, len(symbols), 56):
        page = sheet("Hand-drawn symbols")
        for slot, char in enumerate(symbols[start:start+56]):
            row, column = divmod(slot, 8)
            x, y = 38 + 76*column, 105 + 104*row
            page.insert_text((x, y), f"U+{ord(char):04X}", fontsize=10, color=blue)
            run(y+44, char, 23, x=x, calt=False)
    doc.save(font.parent / "proof.pdf", deflate=True, no_new_id=True)

    # Keep the source atlas separate from the compact reading proof.
    doc = pdf.open()
    for i, entry in enumerate(entries):
        slot = i % 24
        if not slot:
            page = sheet("Source   /   outline")
        x, y = 34+310*(slot % 2), 72+61*(slot//2)
        char = entry["char"]
        title = char if char.isascii() and not entry.get("symbol") else f"U+{ord(char):04X}"
        page.insert_text((x, y+24), title, fontsize=10, color=blue)
        page.insert_text((x, y+39), f'p{entry["page"]} v{entry["variant"]}', fontsize=8)
        source = font.parent / "sources"
        page.insert_image(pdf.Rect(x+44, y, x+163, y+60),
                          filename=str(source / (entry["sample"]+".png")))
        with pdf.open(source / entry["selected_svg"]) as svg, pdf.open("pdf", svg.convert_to_pdf()) as vector:
            page.show_pdf_page(pdf.Rect(x+169, y, x+288, y+60), vector, 0)
    doc.save(font.parent / "atlas.pdf", deflate=True, no_new_id=True)
