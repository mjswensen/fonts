# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["fonttools==4.69.1"]
# ///
"""Export a standalone static weight; pin other axes at their defaults."""
import re
import sys

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont


def export(path, weight, output):
    with TTFont(path, recalcTimestamp=False) as font:
        axis = next(axis for axis in font["fvar"].axes if axis.axisTag == "wght")
        if not axis.minValue <= weight <= axis.maxValue:
            raise ValueError("Weight outside the font's range")
        family = font["name"].getBestFamilyName()
        label = next((font["name"].getDebugName(instance.subfamilyNameID)
                      for instance in font["fvar"].instances
                      if instance.coordinates["wght"] == weight), None) or f"Weight {weight}"
        instantiateVariableFont(font, {"wght": weight}, inplace=True, static=True)
        # Distinguish standalone instances from the installed variable family.
        family = family.removesuffix(" Variable") + " Static"
        full = f"{family} {label}"
        ps = re.sub(r"[^a-zA-Z0-9]", "", family)[:50] + f"-{weight}"
        names = font["name"]
        for key, value in {1: full, 2: "Regular", 3: ps, 4: full, 6: ps, 16: family, 17: label}.items():
            names.removeNames(nameID=key)
            for platform in [(3, 1, 1033), (1, 0, 0)]:
                if platform[0] == 1 and not value.isascii():
                    continue
                names.setName(value, key, *platform)
        names.removeNames(nameID=25)
        font.save(output)


if __name__ == "__main__":
    export(sys.argv[1], int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else sys.stdout.buffer)
