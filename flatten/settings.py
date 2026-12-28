"""One TOML file per state. See states/_template.toml for what each setting means."""
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).parents[1]


class Stop(Exception):
  """A check failed. The message says what to look at."""


def load(name):
  path = ROOT / "states" / f"{name}.toml"
  if not path.exists():
    raise Stop(f"No settings at {path}. Copy states/_template.toml to start.")
  s = tomllib.loads(path.read_text())
  missing = [k for k in ("abbr", "name", "title", "finding", "cities") if not s.get(k)]
  if missing:
    raise Stop(f"{path.name} is missing: {', '.join(missing)}")
  for key in ("title", "finding"):
    if "{{" in s[key] or "}}" in s[key]:
      raise Stop(f"{path.name}: {key} has doubled braces. Use single braces for a placeholder.")
    typed = [d for d in re.findall(r"\d[\d.,]*", re.sub(r"\{[^}]*\}", "", s[key])) if d.strip(".,") not in ("1983", "2022")]
    if typed:
      raise Stop(f"{path.name}: {key} has typed numbers {typed}. Use a placeholder such as {{spc83.within}}, so the text always matches the data.")
  s["id"], s["data"], s["output"] = name, ROOT / "data" / name, ROOT / "output" / name
  return s
