"""Measure every system on a 1 km grid, check it, and write output/<state>/figures.json."""
from collections import Counter
import json

import numpy as np

from . import check
from .zones import KINDS, LABELS, Grid, measure, systems


def run(s):
  folder, target = s["data"], s["output"] / "figures.json"
  for old in (target, s["output"] / "poster.png"):  # so that nothing stale is left after a failed check
    old.unlink(missing_ok=True)
  sources = check.untouched(folder)
  geoid = json.loads((folder / "geoid.json").read_text())
  grid = Grid(folder, 4)
  outline, land, sets = systems(s, grid)
  notes, out = [check.published(folder, sets)], {}
  for name, zones in sets.items():
    v, at = measure(grid, zones, land, geoid["mean"], whole=name in ("utm", "spc83"))
    have = v[np.isfinite(v)]
    notes.append(check.coverage(name, have.size / land.sum(), int(((grid.stacked([z["shape"] for z in zones]) > 1) & land).sum()), int(land.sum())))
    each = []
    for i, z in enumerate(zones):
      own = v[at == i]
      one = dict(name=z["name"], square_miles=round(own.size * (grid.cell / 1609.344) ** 2))
      if own.size:
        one |= dict(low=round(float(own.min()), 2), high=round(float(own.max()), 2), within=round(float((abs(own) <= 1).mean() * 100), 1))
      if "kind" in z:
        one |= dict(code=z["code"], projection=KINDS[z["kind"]], designed_by=z["designer"])
      each.append(one)
    out[name] = dict(label=LABELS[name], count=len(zones), low=round(float(have.min()), 2), high=round(float(have.max()), 2),
                     within=round(float((abs(have) <= 1).mean() * 100), 1), cover=round(have.size / land.sum() * 100, 1),
                     projections=dict(Counter(z["kind"] for z in zones if "kind" in z)), zones=each)
  notes.append(check.expected(s, out))
  ground = grid.z[land] / .3048
  result = dict(state=s["name"], units="feet per mile, map against ground; negative means the mapped mile is shorter", grid_km=1, geoid=geoid, ground_feet=dict(low=round(float(ground.min())), mean=round(float(ground.mean())), high=round(float(ground.max()))),
                status="SPCS2022 is a beta design and is not in official use", checks=notes, sources=sources, systems=out)
  s["output"].mkdir(parents=True, exist_ok=True)
  target.write_text(json.dumps(result, indent=1) + "\n")
  for n in notes:
    print("passed ", n)
  print(f"\n{'':22}{'zones':>6}{'low':>8}{'high':>8}{'within 1 ft':>13}{'of state':>10}")
  for f in out.values():
    print(f"{f['label']:22}{f['count']:>6}{f['low']:>+8.2f}{f['high']:>+8.2f}{f['within']:>12.1f}%{f['cover']:>9.1f}%")
  return result
