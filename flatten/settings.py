# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""One TOML file per state. See states/_template.toml for what each setting means."""
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).parents[1]
NAME = r"[a-z0-9][a-z0-9_-]*"
PLACEHOLDER = r"\{(utm|spc83|state|complete|partial)\.(within|low|high|count|cover)\}"


class Stop(Exception):
  """A check failed. The message says what to look at."""


def text(where, words):
  """Poster text may only take its numbers from the figures."""
  rest = re.sub(PLACEHOLDER, "", words)
  if "{" in rest or "}" in rest:
    raise Stop(f"{where} has a placeholder this code does not know. Use forms such as {{spc83.within}}. The template lists them.")
  typed = [d for d in re.findall(r"\d[\d.,]*", rest) if d.strip(".,") not in ("1983", "2022")]
  if typed:
    raise Stop(f"{where} has typed numbers {typed}. Use a placeholder such as {{spc83.within}}, so the text always matches the data.")
  used = {(a, b) for a, b in re.findall(PLACEHOLDER, words)}
  if any(a == "partial" and b in ("within", "low", "high") for a, b in used) and ("partial", "cover") not in used:
    raise Stop(f"{where} gives a low-distortion figure without saying how much of the state those zones cover. Add {{partial.cover}}.")


KEYS = {"abbr", "name", "title", "finding", "cities", "credit", "spc83_counties", "expected"}


def clear(name, files=("figures.json", "poster.png")):
  """Remove earlier results before anything can stop, so that a poster never outlives the settings it came from."""
  if re.fullmatch(NAME, name):
    for old in files:
      (ROOT / "output" / name / old).unlink(missing_ok=True)


def load(name):
  if not re.fullmatch(NAME, name):
    raise Stop(f"'{name}' is not a state file name. Use the name of a file in states/, such as colorado.")
  path = ROOT / "states" / f"{name}.toml"
  if not path.exists():
    raise Stop(f"No settings at {path}. Copy states/_template.toml to start.")
  try:
    s = tomllib.loads(path.read_text(encoding="utf-8"))
  except ValueError as problem:
    raise Stop(f"{path.name} can't be read: {problem}") from None
  missing = [k for k in ("abbr", "name", "title", "finding", "cities") if not s.get(k)]
  if missing:
    raise Stop(f"{path.name} is missing: {', '.join(missing)}")
  if unknown := set(s) - KEYS:
    raise Stop(f"{path.name} has settings this code does not know: {', '.join(sorted(unknown))}")
  for city in s["cities"]:
    if len(city) != 3 or re.search(r"\d", city[0]):
      raise Stop(f"{path.name}: each city is a name, a latitude and a longitude. This one is not: {city}")
  for key in ("title", "finding", "credit"):
    text(f"{path.name}: {key}", s.get(key, ""))
  s["id"], s["data"], s["output"] = name, ROOT / "data" / name, ROOT / "output" / name
  return s
