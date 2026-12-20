# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#   "fonttools==4.69.1", "numpy==2.5.5", "pymupdf==1.26.7",
#   "shapely==2.1.2", "uharfbuzz==0.57.0",
# ]
# ///
"""Draw a subset of the saved Matt Hand outlines at trial weights."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf as pdf
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from shapely import STRtree, linestrings
from shapely.geometry import LinearRing, Polygon


ROOT = Path(__file__).resolve().parent
FONT = ROOT / "dist/MattHand-Regular.ttf"
OUTPUT = ROOT / "review/variable-weight/proof.pdf"
GROUPS = ("a c e f g h i l m n", "o r s t M 8 & th ff")
WEIGHTS = (300, 400, 500, 600)
# Per-edge motion, in font units, before limits. 500 is halfway to 600.
OFFSETS = {300: -14, 600: 28}
STEPS = np.linspace(.025, 1, 40)
INK = (.12, .16, .19)
MUTED = (.29, .37, .41)
ACCENT = (.09, .34, .36)
RULE = (.83, .87, .87)
PAPER = (.97, .96, .93)
REFERENCE = (.91, .95, .94)


def cross(a, b):
    return a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]


def segments(glyph):
    """Return each line/quadratic as coefficients of the saved glyf points."""
    count = len(glyph.coordinates)
    points = np.eye(count)
    start = 0
    for end in glyph.endPtsOfContours:
        indices = list(range(start, end+1))
        start = end+1
        on_curve = [i for i in indices if glyph.flags[i] & 1]
        if on_curve:
            first = indices.index(on_curve[0])
            indices = indices[first:] + indices[:first]
        # Insert implied points between consecutive quadratic controls.
        expanded = []
        for i, j in zip(indices, indices[1:] + indices[:1]):
            expanded.append((points[i], bool(glyph.flags[i] & 1)))
            if not (glyph.flags[i] & 1 or glyph.flags[j] & 1):
                expanded.append(((points[i]+points[j])/2, True))
        if not on_curve:
            expanded = expanded[-1:] + expanded[:-1]
        result = []
        previous = 0
        for i, (_, on) in enumerate(expanded[1:] + expanded[:1], 1):
            if on:
                result.append(np.array([p for p, _ in expanded[previous:i]]
                                       + [expanded[i % len(expanded)][0]]))
                previous = i
        yield result


def sample(contour, points, spacing=5):
    """Sample each segment, retaining the same parameter positions for trials."""
    rows = []
    for segment in contour:
        length = np.linalg.norm(np.diff(segment @ points, axis=0), axis=1).sum()
        t = np.linspace(0, 1, max(4, int(np.ceil(length/spacing))), endpoint=False)[:, None]
        if len(segment) == 2:
            rows.append((1-t)*segment[0] + t*segment[1])
        else:
            rows.append((1-t)**2*segment[0] + 2*t*(1-t)*segment[1] + t**2*segment[2])
    return np.vstack(rows)


def topology(paths):
    """Return winding and nesting, or reject intersecting/collapsed rings."""
    rings = [LinearRing(path) for path in paths]
    polygons = [Polygon(ring) for ring in rings]
    if any(not p.is_valid or not p.area for p in polygons):
        return None
    nesting = []
    for i, a in enumerate(polygons):
        for j, b in enumerate(polygons[i+1:], i+1):
            if a.disjoint(b):
                continue
            if a.boundary.intersects(b.boundary):
                return None
            nesting.append((i, j) if a.contains(b) else (j, i))
    return tuple(r.is_ccw for r in rings), tuple(nesting)


def clearances(samples, points):
    """Measure distance to the next ink edge on either side of each chord."""
    basis = np.vstack(samples)
    next_basis = np.vstack([np.roll(rows, -1, axis=0) for rows in samples])
    starts = basis @ points
    edges = (next_basis - basis) @ points
    lengths = np.linalg.norm(edges, axis=1)
    keep = lengths > 1e-6
    starts, edges, lengths = starts[keep], edges[keep], lengths[keep]
    normals = np.column_stack((-edges[:, 1], edges[:, 0])) / lengths[:, None]
    room = np.full((len(starts), 2), np.inf)
    # Nonzero fill: ink is to the right of both outer and inner TT contours.
    for i, (origin, ray) in enumerate(zip(starts+edges/2, normals)):
        vector = starts - origin
        denominator = cross(ray, edges)
        valid = abs(denominator) > 1e-6
        along_edge = cross(vector[valid], ray) / denominator[valid]
        along_ray = cross(vector[valid], edges[valid]) / denominator[valid]
        hits = along_ray[(along_edge >= 0) & (along_edge <= 1)]
        room[i] = (min(-hits[hits < -.01], default=np.inf),
                   min(hits[hits > .01], default=np.inf))
    return ((basis+next_basis)[keep]/2, lengths, normals, room)


def crossing_sites(samples, points, trial):
    """Locate the original edges involved in sampled contour crossings."""
    basis = np.vstack(samples)
    next_basis = np.vstack([np.roll(rows, -1, axis=0) for rows in samples])
    next_index = []
    start = 0
    for rows in samples:
        next_index.extend(np.roll(np.arange(start, start+len(rows)), -1))
        start += len(rows)
    next_index = np.array(next_index)
    a, b = basis @ trial, next_basis @ trial
    keep = np.flatnonzero(np.linalg.norm(b-a, axis=1) > 1e-6)
    edges = linestrings(np.stack((a[keep], b[keep]), axis=1))
    left, right = keep[STRtree(edges).query(edges, predicate="intersects")]
    separate = (left < right) & (next_index[left] != right) & (next_index[right] != left)
    crossed = np.unique(np.concatenate((left[separate], right[separate])))
    return (basis[crossed]+next_basis[crossed]) @ points / 2


@dataclass
class Study:
    char: str
    variant: int
    contours: list
    points: dict
    reductions: dict
    local_passes: dict


def study(row, glyph, *, offsets=OFFSETS, integer=False):
    points = np.asarray(glyph.coordinates, dtype=float)
    contours = list(segments(glyph))
    samples = [sample(contour, points) for contour in contours]
    fine_samples = [sample(contour, points, spacing=.4) for contour in contours]
    fine_paths = [rows @ points for rows in fine_samples]
    original = topology(fine_paths)
    if original is None:
        raise ValueError(f'Intersecting original contours: {row["sample"]}')
    basis, lengths, normals, room = clearances(samples, points)
    # Fit the existing controls to the requested motion across the curve.
    # Arc-length weights avoid giving densely traced knots excess influence.
    # A small penalty keeps unconstrained controls from overshooting.
    weights = np.sqrt(lengths)
    matrix = basis * weights[:, None]
    fit = np.linalg.solve(matrix.T @ matrix + .25*np.eye(len(points)), matrix.T)
    masters = {400: points}
    reductions = {}
    local_passes = {}
    for weight, offset in offsets.items():
        cap = .22 * room[:, int(offset > 0)]
        if offset > 0:
            # Heavier ink should still have thin upstrokes and tapered ends.
            cap = np.minimum(cap, .32 * room[:, 0])
        motion = np.sign(offset) * np.minimum(abs(offset), cap)
        sites = basis @ points
        def conflicts(delta):
            fine_delta = [rows @ delta for rows in fine_samples]
            invalid = []
            for fraction in STEPS:
                paths = [base+shift*fraction for base, shift in zip(fine_paths, fine_delta)]
                if topology(paths) != original:
                    invalid.append(points+delta*fraction)
            if integer:
                # Static instances round their interpolated points to font units.
                for fraction in (.25, .5, .75):
                    trial = np.floor(points + delta*fraction + .5)
                    if topology([rows @ trial for rows in fine_samples]) != original:
                        invalid.append(trial)
            return invalid

        for attempt in range(9):
            delta = fit @ (normals * (motion*weights)[:, None])
            if integer:
                delta = np.rint(delta)
            invalid = conflicts(delta)
            if not invalid:
                break
            if attempt == 8:
                break
            trials = invalid if not integer else invalid[::max(1, len(invalid)//3)]
            crossings = np.vstack([crossing_sites(fine_samples, points, trial) for trial in trials])
            if not len(crossings):
                break
            # Keep motion away from the collision but blend back smoothly
            # along the neighboring curves. Leave the rest of the glyph alone.
            distance = np.linalg.norm(sites[:, None]-crossings, axis=2).min(axis=1)
            motion *= 1 - .75*np.exp(-.5*(distance/32)**2)
        scale = 1
        if invalid:
            # A final fallback for collisions the local correction could not
            # resolve. Keep testing intermediate positions as well as endpoints.
            for scale in (.85, .7, .55, .4, .25, .1, 0):
                candidate = np.rint(delta*scale) if integer else delta*scale
                if not conflicts(candidate):
                    delta = candidate
                    break
        masters[weight] = points + delta
        reductions[weight] = scale
        local_passes[weight] = attempt
    masters[500] = (points+masters[600])/2
    return Study(row["char"], row["variant"], contours, masters, reductions, local_passes)


def draw_glyph(shape, glyph, weight, x, y, size, upm):
    scale = size/upm
    for contour in glyph.contours:
        for segment in contour:
            p = segment @ glyph.points[weight] * (scale, -scale) + (x, y)
            if len(p) == 2:
                shape.draw_line(*p)
            else:
                a, b, c = p
                shape.draw_bezier(a, a+(b-a)*2/3, c+(b-c)*2/3, c)
    shape.finish(color=None, fill=INK, closePath=False)


def text(page, x, y, label, size=10, *, bold=False, color=MUTED):
    page.insert_text((x, y), label, fontsize=size, color=color,
                     fontname="hebo" if bold else "helv")


def sheet(doc, title, subtitle, folio):
    page = doc.new_page(width=612, height=792)
    page.draw_rect(page.rect, color=None, fill=PAPER)
    text(page, 34, 36, "MATT HAND   /   WEIGHT STUDY", 9, bold=True, color=ACCENT)
    text(page, 34, 76, title, 31, bold=True, color=INK)
    text(page, 35, 98, subtitle)
    page.draw_line((34, 747), (578, 747), color=RULE, width=.6)
    text(page, 34, 767, "OUTLINE EXPERIMENT   /   PROFILE B REGULAR", 8, bold=True)
    text(page, 540, 767, f"{folio:02d} / 03", 8, bold=True)
    return page


def grid(doc, glyphs, font, title, page_number):
    page = sheet(doc, title, "64 pt  /  Shared scale and baselines  /  v = worksheet sample", page_number)
    top, columns, width, size = 145, (86, 209, 332, 455), 123, 64
    upm = font["head"].unitsPerEm
    heights = [(max(30, font["glyf"][name].yMax*size/upm)+7,
                max(10, -font["glyf"][name].yMin*size/upm)+5) for name, _ in glyphs]
    bottom = top + sum(above+below for above, below in heights)
    if bottom > 739:
        raise ValueError(f"Grid exceeds page height: {title}")
    page.draw_rect((209, 113, 332, bottom), color=None, fill=REFERENCE)
    captions = ("LIGHT TRIAL", "SAVED REGULAR", "MEDIUM TRIAL", "SEMIBOLD TRIAL")
    for x, weight, caption in zip(columns, WEIGHTS, captions):
        text(page, x+8, 132, str(weight), 14, bold=True, color=INK)
        text(page, x+42, 131, caption, 7, bold=True, color=ACCENT)
    row = top
    for (name, glyph), (above, below) in zip(glyphs, heights):
        y = row+above
        text(page, 35, row+24, glyph.char, 13, bold=True, color=INK)
        text(page, 35, row+40, f"v{glyph.variant}", 8)
        page.draw_line((34, row), (578, row), color=RULE, width=.55)
        page.draw_line((86, y), (578, y), color=RULE, width=.45, dashes="[2 3] 0")
        advance = font["hmtx"][name][0] * size/upm
        drawing = page.new_shape()
        for x, weight in zip(columns, WEIGHTS):
            draw_glyph(drawing, glyph, weight, x+(width-advance)/2, y, size, upm)
        drawing.commit()
        row += above+below
    page.draw_line((34, bottom), (578, bottom), color=RULE, width=.55)


def reading_page(doc, studies, font, shaper):
    page = sheet(doc, "Weight in context", "Print at 100%  /  Identical advances  /  Saved kerning and ligatures",
                 3)
    upm = font["head"].unitsPerEm
    lines = ((12, "eight small things & one more coffee"),
             (16, "eight small things & one more coffee"),
             (24, "the same coffee & 8 more"))
    for i, weight in enumerate(WEIGHTS):
        top = 119 + i*150
        if weight == 400:
            page.draw_rect((34, top, 578, top+150), color=None, fill=REFERENCE)
        page.draw_line((34, top), (578, top), color=RULE, width=.6)
        text(page, 47, top+29, str(weight), 17, bold=True, color=INK)
        text(page, 47, top+46, "SAVED" if weight == 400 else "TRIAL", 8, bold=True, color=ACCENT)
        drawing = page.new_shape()
        for y, (size, line) in zip((top+39, top+81, top+127), lines):
            text(page, 108, y, f"{size} pt", 8)
            buf = hb.Buffer()
            buf.add_str(line)
            buf.guess_segment_properties()
            hb.shape(shaper, buf, {"calt": False})
            x = 147
            shaped_names = [font.getGlyphName(info.codepoint) for info in buf.glyph_infos]
            if "t_h" not in shaped_names or "f_f" not in shaped_names:
                raise ValueError(f"Expected saved ligatures in {line!r}")
            for name, pos in zip(shaped_names, buf.glyph_positions):
                if name != "space":
                    draw_glyph(drawing, studies[name], weight, x+pos.x_offset*size/upm,
                               y-pos.y_offset*size/upm, size, upm)
                x += pos.x_advance*size/upm
            if x > 574:
                raise ValueError(f"Reading line exceeds width at {size} pt")
        drawing.commit()
    text(page, 35, 736, "Contextual alternates are off to keep letterforms fixed across all four weights.", 8)


def main():
    source = FONT.parent / "sources/catalog.json"
    if not FONT.is_file() or not source.is_file():
        raise SystemExit("The saved Regular and source catalog are required; see matt-hand/README.md.")
    catalog = json.loads(source.read_text())
    shaper = hb.Font(hb.Face(FONT.read_bytes()))
    with TTFont(FONT, checkChecksums=2) as font, pdf.open() as doc:
        rows = {row["glyph"]: row for row in catalog}
        cmap = font.getBestCmap()
        groups = [[cmap[ord(char)] if len(char) == 1 else "_".join(char)
                   for char in chars.split()] for chars in GROUPS]
        studies = {}
        for name in (name for group in groups for name in group):
            row = rows[name]
            if not row["selected_svg"].endswith("-B.svg"):
                raise ValueError(f'Expected profile B: {row["sample"]}')
            glyph = font["glyf"][name]
            if row["advance"] != font["hmtx"][name][0]:
                raise ValueError(f'TTF and catalog out of sync: {row["sample"]}')
            studies[name] = study(row, glyph)
        for page_number, (group, title) in enumerate(zip(groups, ("Stroke and taper", "Counters and joins")), 1):
            grid(doc, [(name, studies[name]) for name in group], font, title, page_number)
        reading_page(doc, studies, font, shaper)
        doc.set_metadata({"title": "Matt Hand | Variable-weight outline study",
                          "subject": "Local review of 19 saved Regular outlines at four weights"})
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        doc.save(OUTPUT, deflate=True, no_new_id=True)
    print(f"Checked {len(studies)} outlines; saved {OUTPUT.relative_to(ROOT)}")
    for glyph in studies.values():
        for weight, scale in glyph.reductions.items():
            passes = glyph.local_passes[weight]
            if passes or scale != 1:
                print(f"  {glyph.char} v{glyph.variant}, {weight}: "
                      f"{passes} local passes; global scale {scale:.0%}")


if __name__ == "__main__":
    main()
