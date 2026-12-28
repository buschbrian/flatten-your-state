"""python -m flatten all colorado"""
import sys

from .settings import Stop, load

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
  s, command = load(args[1]), args[0]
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
