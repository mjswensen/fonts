"""Local playground adapter. Each request runs in its own build process."""
import base64
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import tomlkit
from PIL import Image

from proofs import proof
from review import CONFIG, DEFAULT_PROFILE, ROOT, trace
from variable import compile_variable

SETTINGS = ROOT / "samples.toml"
DIST = ROOT / "dist"
FONT = "MattHand-Regular.ttf"


def revision():
    return hashlib.sha256(SETTINGS.read_bytes() + (DIST / FONT).read_bytes()).hexdigest()


def state(entries):
    metrics = CONFIG["metrics"]
    return dict(revision=revision(), entries=entries, em=metrics["em"],
                spacing={key: metrics[key] for key in ("space", "bearing")},
                profile=CONFIG["profiles"][DEFAULT_PROFILE], overrides=CONFIG["overrides"])


def bounded(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError("Setting outside supported range")
    return value


def edit(data, entries, stage):
    doc = tomlkit.parse(SETTINGS.read_text())
    for key, limits in {"space": (60, 190), "bearing": (0, 16)}.items():
        value = int(bounded(data["spacing"][key], *limits))
        doc["metrics"][key] = CONFIG["metrics"][key] = value

    rows = {row["sample"]: row for row in entries}
    previews = {}
    for name, changes in data["traces"].items():
        row = rows[name]
        if name not in doc["overrides"]:
            doc["overrides"][name] = tomlkit.inline_table()
        for key, limits in {"sigma": (0.7, 3), "inset": (0.3, 2)}.items():
            value = bounded(changes[key], *limits)
            doc["overrides"][name][key] = value
            CONFIG["overrides"].setdefault(name, {})[key] = value
        options = CONFIG["profiles"][DEFAULT_PROFILE] | CONFIG["overrides"][name]
        with Image.open(stage / "sources" / f"{name}.png") as crop:
            svg = trace(np.asarray(crop.convert("L")), **options)
        (stage / "sources" / row["selected_svg"]).write_text(svg)
        previews[name] = svg
    return tomlkit.dumps(doc), previews


def request(action, data, compile_font, validate):
    entries = json.loads((DIST / "sources/catalog.json").read_text())
    if action == "state":
        return state(entries)
    if action not in ("draft", "save") or data["revision"] != revision():
        raise ValueError("The build changed. Reload the playground before editing.")

    with TemporaryDirectory(dir=ROOT, prefix=".stage-") as folder:
        work = Path(folder)
        stage = work / "dist"
        # Compile from the original crops and unaffected vectors. Only a saved,
        # validated build replaces the live directory and configuration.
        if action == "save":
            shutil.copytree(DIST, stage)
        else:
            shutil.copytree(DIST / "sources", stage / "sources")
        settings, previews = edit(data, entries, stage)
        compile_font(entries, stage)
        font = stage / FONT
        shape = validate(entries, font)
        variable = compile_variable(stage, entries, CONFIG.get("weight_offsets", {}), proof=action == "save")
        if action == "draft":
            return dict(font=base64.b64encode(variable).decode(), previews=previews, entries=entries)

        proof(ROOT, font, shape, CONFIG["metrics"]["em"]*10, entries)
        (stage / "previous").mkdir(exist_ok=True)
        shutil.copyfile(DIST / FONT, stage / "previous" / FONT)
        updated = work / "samples.toml"
        updated.write_text(settings)
        if data["revision"] != revision():
            raise ValueError("Settings changed during the build. Please reload.")
        old = work / "old"
        DIST.rename(old)
        try:
            stage.rename(DIST)
            updated.replace(SETTINGS)
        except OSError:
            if DIST.exists():
                DIST.rename(stage)
            old.rename(DIST)
            raise
        return state(entries)
