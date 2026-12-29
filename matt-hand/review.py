# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#   "numpy==2.5.5", "opencv-python-headless==5.1.0.95",
#   "pillow==13.0.0", "potracer==0.0.4", "pymupdf==1.26.7",
# ]
# ///
"""Produce a local comparison proof, with coordinates in original scan pixels."""
import json
import tomllib
from pathlib import Path

import cv2
import numpy as np
import potrace
import pymupdf as pdf
from PIL import Image

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "review"
CONFIG = tomllib.loads((ROOT / "samples.toml").read_text())
DEFAULT_PROFILE = CONFIG["default_profile"]


def register(scan, points):
    # Four registration crosses at known worksheet coordinates.
    template = np.zeros((75, 75), np.uint8)
    cv2.line(template, (12, 37), (62, 37), 255, 5)
    cv2.line(template, (37, 12), (37, 62), 255, 5)
    observed = []
    for point in points:
        x, y = (round(v * 600 / 72) - 120 for v in point)
        patch = 255 - np.asarray(scan.crop((x, y, x+240, y+240)).convert("L"))
        scores = cv2.matchTemplate(patch, template, cv2.TM_CCOEFF_NORMED)
        _, score, _, (dx, dy) = cv2.minMaxLoc(scores)
        if score < 0.55:
            raise ValueError(f"Uncertain corner at {x}, {y}: {score}")
        observed.append((x + dx + 37, y + dy + 37))
    return cv2.getPerspectiveTransform(np.float32(points), np.float32(observed))


def catalog(output=OUT, full=False):
    with pdf.open(ROOT / "reference/handwriting-collection.pdf") as blank:
        for n, repeats in [(2, 6), (3, 6), (4, 4)]:
            page = blank[n-1]
            drawings = page.get_drawings()
            boxes = [d["rect"] for d in drawings if d["items"][0][0] == "re"]
            marks = [(r.x0 + 3, r.y0) for d in drawings
                     if (r := d["rect"]).width == 6 and r.height == 0]
            labels = [w[4] for w in page.get_text("words") if 115 < w[1] < 730]
            assert len(boxes) == repeats * len(labels)
            with Image.open(ROOT / f"scans/page-{n:02}.png") as scan:
                transform = register(scan, marks)
                for i, box in enumerate(boxes):
                    char, variant = labels[i // repeats], i % repeats + 1
                    corners = np.float32([[list(box.tl), list(box.br)]])
                    bounds = cv2.perspectiveTransform(corners, transform).round().astype(int)
                    x, y, right, bottom = bounds.flatten().tolist()
                    name = f"U{ord(char):04X}-{variant}"
                    y -= CONFIG["extra_top"].get(name, 0)
                    bottom += CONFIG["extra_bottom"].get(name, 0)
                    crop = scan.crop((x, y, right, bottom))
                    gray = np.asarray(crop.convert("L"))
                    # Ignore borders and the left baseline tick for presence checks only.
                    core = gray[10:-10, 65:-15]
                    area = int(np.sum(cv2.GaussianBlur(core, (5, 5), 1) < 180))
                    entry = dict(page=n, char=char, variant=variant, box=[x,y,right,bottom],
                                 dark_pixels=area)
                    if full or variant in CONFIG["samples"].get(char, []):
                        entry["sample"] = name
                        entry["selected_svg"] = f"{name}-{DEFAULT_PROFILE}.svg"
                        crop.save(output / f"{name}.png")
                        yield entry, gray
                    else:
                        yield entry, None


def trace(gray, sigma, cutoff, inset, tolerance, left=65, right=-15):
    # Oversample for fractional-pixel control of the edge after recovering light ink.
    smooth = cv2.GaussianBlur(gray, (0, 0), sigma)
    # Exclude the left tick, with per-sample exceptions for wide forms.
    smooth[:, :left] = smooth[:, right:] = 255
    scale = 3
    ink = cv2.resize(smooth, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) < cutoff
    distance = cv2.distanceTransform(ink.astype(np.uint8), cv2.DIST_L2, 5)
    paths = potrace.Bitmap(distance <= inset*scale).trace(
        turdsize=6*scale**2, opttolerance=tolerance*scale)
    commands = []

    def xy(p):
        return f"{p.x/scale:.3f} {p.y/scale:.3f}"

    for curve in paths:
        commands.append(f"M{xy(curve.start_point)}")
        for s in curve:
            if s.is_corner:
                commands.append(f"L{xy(s.c)} {xy(s.end_point)}")
            else:
                commands.append(f"C{xy(s.c1)} {xy(s.c2)} {xy(s.end_point)}")
        commands.append("Z")
    if not commands:
        raise ValueError("Empty trace")
    h, w = gray.shape
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">'
            f'<path fill-rule="evenodd" d="{" ".join(commands)}"/></svg>')


def trace_sample(entry, gray):
    settings = CONFIG["profiles"][DEFAULT_PROFILE]
    if entry.get("symbol"):
        settings = settings | dict(left=0, right=gray.shape[1])
    return trace(gray, **(settings | CONFIG["overrides"].get(entry["sample"], {})))


def proof(samples):
    doc = pdf.open()
    for index, entry in enumerate(samples):
        row = index % 6
        if row == 0:
            page = doc.new_page(width=710, height=820)
            page.insert_text((26, 37), "Matt Hand   /   Outline study", fontsize=21)
            page.insert_text((26, 58), "Original scale relationships retained   /   p = scan page, v = sample number")
            for x, label in [(116, "SCAN"), (318, "A   /   finer edge"), (520, "B   /   softer edge")]:
                if label.startswith(DEFAULT_PROFILE + " "):
                    label += "   (selected)"
                page.insert_text((x, 87), label, fontsize=11, fontname="hebo")
        y = 96 + row * 118
        page.draw_line((26, y), (684, y), color=(.81, .84, .86), width=.6)
        page.insert_text((26, y+55), entry["char"], fontsize=23)
        page.insert_text((26, y+75), f'p{entry["page"]}   v{entry["variant"]}', fontsize=10)
        name = entry["sample"]
        x0, y0, x1, y1 = entry["box"]
        for col, suffix in enumerate([".png", "-A.svg", "-B.svg"]):
            x = 92 + col * 201
            top = y + 59 - (y1-y0)/4
            rect = pdf.Rect(x, top, x+(x1-x0)/2, top+(y1-y0)/2)
            file = OUT / (name + suffix)
            if col == 0:
                page.insert_image(rect, filename=str(file))
            else:
                with pdf.open(file) as svg, pdf.open("pdf", svg.convert_to_pdf()) as vector:
                    page.show_pdf_page(rect, vector, 0)
    doc.save(OUT / "proof.pdf", deflate=True, no_new_id=True)


def main():
    if DEFAULT_PROFILE not in CONFIG["profiles"]:
        raise ValueError(f"Unknown default profile: {DEFAULT_PROFILE}")
    OUT.mkdir(exist_ok=True)
    entries, samples = [], []
    for entry, gray in catalog():
        entries.append(entry)
        if gray is not None:
            samples.append(entry)
            for label, settings in CONFIG["profiles"].items():
                svg = trace(gray, **settings)
                (OUT / f'{entry["sample"]}-{label}.svg').write_text(svg)
    assert len(samples) == sum(map(len, CONFIG["samples"].values()))
    (OUT / "catalog.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False))
    proof(samples)
    print(f"{len(entries)} cells, {len(samples)} comparisons: {OUT / 'proof.pdf'}")


if __name__ == "__main__":
    main()
