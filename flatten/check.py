"""Checks that stop the run. Nothing is written unless all of them pass."""
import hashlib
import json
import re

import numpy as np

from .settings import Stop
from .zones import projection


def number(text):
  return float(str(text).replace(",", ""))


def degrees(text):
  d, m, sec, side = re.fullmatch(r"(\d+)°(\d+)'(?:([\d.]+)\")?([NSEW])", text.replace(" ", "")).groups()
  return (int(d) + int(m) / 60 + float(sec or 0) / 3600) * (-1 if side in "SW" else 1)


def untouched(folder):
  """The downloads are still the files that were fetched."""
  record = folder / "sources.json"
  if not record.exists():
    raise Stop("Run fetch first.")
  sources = json.loads(record.read_text())
  changed = [n for n, digest in sources["sha256"].items() if not (folder / n).exists() or hashlib.sha256((folder / n).read_bytes()).hexdigest() != digest]
  if changed:
    raise Stop(f"Changed since the download: {', '.join(changed)}. Run fetch with --refresh.")
  return sources


def published(folder, sets):
  """The zone layers against two NGS tables: the definitions, and an example point in each zone."""
  table = {r["Zone code"]: r for r in json.loads((folder / "zoneDefinitions.json").read_text())}
  points = {r["Zone code"]: r for r in json.loads((folder / "coordinates.json").read_text())}
  zones = [z for k in ("state", "complete", "partial") for z in sets.get(k, [])]
  codes = [z["code"] for z in zones]
  expected = {c for c, r in table.items() if c[:2] == codes[0][:2] and r["Zone type"] != "Special use"}
  if len(set(codes)) != len(codes) or set(codes) != expected:
    raise Stop(f"The map layers and the NGS definitions list different zones: {sorted(set(codes) ^ expected)}")
  worst_k = worst_m = 0
  for z in zones:
    p, d, e = z["published"], table[z["code"]], points[z["code"]]
    pairs = [(p["ProjScale"], number(d["Projection origin scale"]), 1e-9), (p["Lat0_deg"], degrees(d["Origin latitude"]), 1e-6), (p["Lon0_W_deg"], degrees(d["Origin longitude west"]), 1e-6),
             (p["FalseE_m"], number(d["False easting (m)"]), 1e-3), (p["FalseN_m"], number(d["False northing (m)"]), 1e-3)]
    if d["Proj type"] != p["ProjAbrv"] or any(abs(a - b) > t for a, b, t in pairs) or (p["ProjAbrv"] == "OMC" and abs(p["SkewAz_deg"] - number(d["Skew azimuth (deg)"])) > 1e-6):
      raise Stop(f"Zone {z['code']} {z['name']} differs between the map layer and the NGS definitions.")
    lon, lat = number(e["Longitude west (deg)"]), number(e["Latitude (deg)"])
    proj = projection(p, false=True)
    x, y = proj(lon, lat)
    worst_k = max(worst_k, abs(proj.get_factors(lon, lat).meridional_scale - number(e["Point scale factor"])))
    worst_m = max(worst_m, float(np.hypot(x - number(e["Easting (m)"]), y - number(e["Northing (m)"]))))
  if worst_k > 5e-9 or worst_m > .002:
    raise Stop(f"The projections miss the NGS example points by up to {worst_m:.4f} m and {worst_k:.1e} in scale.")
  return f"{len(zones)} zones match the NGS definitions and example points (worst {worst_m * 1000:.2f} mm, {worst_k:.0e} in scale)"


def coverage(name, share, overlap, land):
  if name in ("state", "complete") and share < .998:
    raise Stop(f"The {name} zones cover {share:.2%} of the state, not all of it.")
  if overlap / land > .001:
    raise Stop(f"Zones of the {name} set overlap on {overlap} of {land} cells.")
  return f"{name}: covers {share:.1%}, {overlap} cells in more than one zone"


def expected(s, figures):
  """The figures a person has already reviewed for this state, if there are any."""
  if not s.get("expected"):
    return "no reviewed figures to compare with yet"
  if set(s["expected"]) != set(figures):
    raise Stop(f"[expected] lists {', '.join(s['expected'])}, and the state has {', '.join(figures)}.")
  wrong = []
  for name, (low, high, within) in s["expected"].items():
    f = figures[name]
    if abs(f["low"] - low) > .11 or abs(f["high"] - high) > .11 or abs(f["within"] - within) > .6:
      wrong.append(f"{name} is {f['low']}, {f['high']}, {f['within']}% and was {low}, {high}, {within}%")
  if wrong:
    raise Stop("The figures moved from the reviewed ones. " + "; ".join(wrong) + ".")
  return f"{len(figures)} systems match the reviewed figures"
