# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""What NGS has for each state, and whether the 1983 zones can be found, as a Markdown table."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from .fetch import CENSUS, NGS, SETS, features
from .settings import Stop
from .zones import county_zones


def ready(state, names):
  try:
    county_zones(state, names)
  except Stop as problem:
    text = str(problem)
    return "look up " + text.split(": ")[1].split(". Look up")[0] if text.startswith("No 1983 zone for") else "needs new code"
  return "ready"


def run():
  with ThreadPoolExecutor(4) as pool:
    layers = {k: pool.submit(features, NGS.format(v), where="1=1", returnGeometry="false") for k, v in SETS.items()}
    counties = pool.submit(features, CENSUS + "State_County/MapServer/1", where="1=1", returnGeometry="false")
  names = defaultdict(list)
  for c in counties.result()["features"]:
    names[c["properties"]["STATE"]].append(c["properties"]["BASENAME"])
  states = defaultdict(lambda: dict.fromkeys(SETS, 0) | {"by": set()})
  for key, layer in layers.items():
    for z in (f["properties"] for f in layer.result()["features"]):
      s = states[(z["StateName"], z["StateAbrv"])]
      s[key] += 1
      s["fips"] = z["ZoneCode"][:2]
      if key != "state":
        s["by"].add(z["DesignBy"])
  print("| State | abbr | Regional (whole state) | Low-distortion (parts) | Designed by | 1983 zones |\n|---|---|---|---|---|---|")
  for (name, abbr), s in sorted(states.items()):
    print(f"| {name} | {abbr} | {s['complete'] or '–'} | {s['partial'] or '–'} | {' and '.join(sorted(s['by'])) or 'statewide zone only'} | {ready(name, names[s['fips']])} |")
