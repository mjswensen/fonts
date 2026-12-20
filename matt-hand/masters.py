"""Fit compatible, integer TrueType weight deltas to the saved Regular."""
import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont

from weight_proof import OFFSETS, study


def fit(task):
    name, glyph, key, offsets = task
    result = study({"char": name, "variant": 1, "sample": name}, glyph,
                   integer=True, offsets=offsets)
    deltas = {str(w): (result.points[w] - result.points[400]).astype(int).tolist()
              for w in offsets}
    return name, dict(key=key, deltas=deltas, reductions=result.reductions,
                      corrections=result.local_passes)


def masters(folder, entries, overrides):
    cache = folder / "sources/weights.json"
    saved = json.loads(cache.read_text()) if cache.exists() else {}
    records, tasks = {}, []
    algorithm = hashlib.sha256(Path(__file__).with_name("weight_proof.py").read_bytes()).digest()
    with TTFont(folder / "MattHand-Regular.ttf") as font:
        for row in entries:
            name = row["glyph"]
            glyph = font["glyf"][name]
            offsets = OFFSETS | {int(k): v for k, v in overrides.get(row["sample"], {}).items()}
            # Translations from bearing or baseline edits don't change the fit.
            coords = np.asarray(glyph.coordinates, dtype="<i4")
            fingerprint = hashlib.sha256(algorithm + (coords-coords[0]).tobytes()
                                         + bytes(glyph.flags) + repr(glyph.endPtsOfContours).encode()
                                         + repr(offsets).encode()).hexdigest()
            if saved.get(name, {}).get("key") == fingerprint:
                records[name] = saved[name]
            else:
                tasks.append((name, glyph, fingerprint, offsets))
    if len(tasks) > 4:
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
            records.update(pool.map(fit, tasks))
    else:
        records.update(map(fit, tasks))
    cache.write_text(json.dumps(records, sort_keys=True, separators=(",", ":")))
    return records
