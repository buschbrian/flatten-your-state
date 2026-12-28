# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""python -m flatten all colorado"""
import sys

from .settings import Stop, clear, load

USE = """usage: python -m flatten COMMAND STATE

  states            list every state's zones, from NGS
  fetch STATE       download the data (add --refresh to download again)
  figures STATE     measure, check and write figures.json
  poster STATE      draw poster.png from the same data
  all STATE         fetch, figures and poster"""


def main(args):
  if args == ["states"]:
    from . import inventory
    return inventory.run()
  if len(args) < 2 or args[0] not in ("fetch", "figures", "poster", "all"):
    sys.exit(USE)
  command = args[0]
  if command in ("figures", "all") or "--refresh" in args:
    clear(args[1])
  if command == "poster":
    clear(args[1], ["poster.png"])
  s = load(args[1])
  from . import fetch, figures, poster
  if command in ("fetch", "all"):
    fetch.run(s, "--refresh" in args)
  if command in ("figures", "all"):
    figures.run(s)
  if command in ("poster", "all"):
    poster.run(s)


try:
  main(sys.argv[1:])
except Stop as problem:
  sys.exit(f"STOPPED: {problem}")
