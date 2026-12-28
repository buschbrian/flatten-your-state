"""What NGS has for each state, as a Markdown table."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json

from .fetch import NGS, SETS, get


def rows(key):
  return [f["attributes"] for f in json.loads(get(NGS.format(SETS[key]) + "/query", where="1=1", outFields="StateAbrv,StateName,DesignBy", returnGeometry="false", f="json"))["features"]]


def run():
  with ThreadPoolExecutor(3) as pool:
    found = dict(zip(SETS, pool.map(rows, SETS)))
  states = defaultdict(lambda: dict.fromkeys(SETS, 0) | {"by": set()})
  for key, zones in found.items():
    for z in zones:
      s = states[(z["StateName"], z["StateAbrv"])]
      s[key] += 1
      if key != "state":
        s["by"].add(z["DesignBy"])
  print("| State | abbr | Regional (whole state) | Low-distortion (parts) | Designed by |\n|---|---|---|---|---|")
  for (name, abbr), s in sorted(states.items()):
    print(f"| {name} | {abbr} | {s['complete'] or '–'} | {s['partial'] or '–'} | {' and '.join(sorted(s['by'])) or 'statewide zone only'} |")
