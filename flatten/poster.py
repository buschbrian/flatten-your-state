# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""One poster per state, 2160 x 2700: the finest zones that cover the state, and the other systems beside them on the same colors."""
import json

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, patheffects, pyplot as plt
from matplotlib.colors import LightSource, to_rgb
import numpy as np
from pyproj import Transformer
import shapely

from .figures import compute
from .settings import Stop
from .zones import LABELS, Grid, measure, read, systems

W, H, EDGE = 2160, 2700, 100
PAPER, INK, MUTED, WATER, SHORE, BARE = "#eee3d0", "#33261c", "#6b5a49", "#c9d9e2", "#7d98a8", "#c6c2bb"
BREAKS = [-4, -2, -1, -.5, .5, 1, 2, 4]
COLORS = ["#0b4a45", "#2c7a70", "#4d9f94", "#8cc0b6", "#e6dcc8", "#dcb888", "#c18b45", "#95602a", "#573611"]
SOURCE = "Layout and code: Flatten Your State by Brian Busch, github.com/buschbrian/flatten-your-state."
INSTALLED = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({"font.family": [f for f in ("Arial", "Liberation Sans", "DejaVu Sans") if f in INSTALLED], "text.color": INK})


def fill(text, figures):
  class Shown:
    def __init__(self, f):
      self.f = f

    def __getattr__(self, key):
      v = self.f[key]
      return f"{v:+.1f}".replace("-", "−") if key in ("low", "high") else str(v) if isinstance(v, int) else f"{v:.0f}" if 1 <= v <= 99 else f"{v:.1f}".removesuffix(".0")
  try:
    return text.format(**{k: Shown(f) for k, f in figures["systems"].items()})
  except (KeyError, AttributeError) as problem:
    raise Stop(f"The poster text uses {problem}, which this state does not have. Systems: {', '.join(figures['systems'])}.") from None


def span(f):
  return f"{f['low']:+.1f} to {f['high']:+.1f} ft per mile".replace("-", "−")


def share(f):
  value = f"{f['within']:.0f}" if 1 <= f["within"] <= 99 else f"{f['within']:.1f}".removesuffix(".0")
  return f"{value}% within 1 foot" + ("" if f["cover"] > 99.5 else f" of the {f['cover']:.0f}% they cover")


def outlines(shapes):
  return [np.asarray(r.coords) for g in shapes for p in shapely.get_parts(g) if p.geom_type == "Polygon" for r in (p.exterior, *p.interiors)]


def run(s):
  """Draw at the widest size, and again with a smaller main map if the page is too full."""
  source, target = s["output"] / "figures.json", s["output"] / "poster.png"
  target.unlink(missing_ok=True)
  if not source.exists():
    raise Stop("There are no checked figures. Run figures first.")
  figures = compute(s)
  if json.loads(source.read_text()) != figures:
    raise Stop("figures.json does not match the data and settings. Run figures again.")
  pictures, less = {}, 0
  for _ in range(4):
    over = page(s, figures, pictures, less)
    if over <= 0:
      return
    less += over
  raise Stop("The poster text does not fit. Shorten the title or the finding.")


def page(s, figures, pictures, less):
  folder = s["data"]
  frame = json.loads((folder / "frame.json").read_text())
  grid = Grid(folder, 2 if frame["cols"] * frame["rows"] > 8e6 else 1)  # 500 m is still finer than the print for a large state
  outline, land, sets = systems(s, grid)
  land &= np.isfinite(grid.z)
  main = "complete" if "complete" in sets else "state"
  others = [k for k in sets if k != main]
  lake = shapely.unary_union([r["geometry"] for r in read(folder, "lakes", grid.crs)] or [shapely.Polygon()]).buffer(120).buffer(-120).intersection(outline)  # the Census cuts lakes at county lines
  wet = grid.inside([lake]) == 0 if not lake.is_empty else np.zeros(land.shape, bool)
  light = LightSource(315, 45).hillshade(np.nan_to_num(grid.z), vert_exag=6, dx=grid.cell, dy=grid.cell)
  shade = np.clip(1 + .3 * (light - np.median(light[land])), .8, 1.06)[..., None]  # flat ground keeps the colors of the key
  palette = np.array([to_rgb(c) for c in COLORS])

  def picture(name):
    if name in pictures:
      return pictures[name]
    v, _ = measure(grid, sets[name], land, figures["geoid"]["mean"], whole=name in ("utm", "spc83"))
    rgb = np.full((*v.shape, 4), (*to_rgb(PAPER), 0.))
    have = np.isfinite(v)
    rgb[land, 3] = 1
    rgb[have, :3] = palette[np.digitize(v[have], BREAKS)]
    rgb[..., :3] = np.clip(rgb[..., :3] * shade, 0, 1)
    rgb[land & ~have, :3] = to_rgb(BARE)
    rgb[wet & land, :3] = to_rgb(WATER)
    pictures[name] = np.rint(rgb * 255).astype("u1")  # a large state needs eight times the memory otherwise
    return pictures[name]

  fig = plt.figure(figsize=(W / 200, H / 200), dpi=200, facecolor=PAPER)
  px = lambda size: size * 72 / 200
  write = lambda x, y, text, size, **more: fig.text(x / W, 1 - y / H, text, size=px(size), va=more.pop("va", "top"), **more)

  def fits(text, size, width, **more):
    """Break the text into lines that fit the width."""
    lines, line = [], ""
    for word in text.split():
      probe = fig.text(0, 0, f"{line} {word}".strip(), size=px(size), **more)
      wide = probe.get_window_extent().width
      probe.remove()
      if wide > width and line:
        lines, line = lines + [line], word
      else:
        line = f"{line} {word}".strip()
    return lines + [line]

  def paragraph(x, y, text, size, width, gap=1.4, **more):
    keep = {k: v for k, v in more.items() if k == "weight"}
    for line in fits(text, size, width, **keep):
      write(x, y, line, size, **more)
      y += size * gap
    return y

  x0, y0, x1, y1 = outline.bounds
  aspect = (x1 - x0) / (y1 - y0)

  def draw(name, x, y, width, line):
    """Draw a system with its top left corner at x, y. The outline stands in for zones that cover everything."""
    height = width / aspect
    ax = fig.add_axes((x / W, 1 - (y + height) / H, width / W, height / H))
    ax.imshow(picture(name), extent=grid.extent, interpolation="antialiased")
    for ring in outlines(shapely.intersection(z["shape"], outline) for z in sets[name]) + outlines([outline]):
      ax.plot(*ring.T, color=INK, lw=line, solid_joinstyle="round")
    ax.set(xlim=(x0, x1), ylim=(y0, y1), aspect="equal")
    ax.axis("off")
    for artist in ax.lines:
      artist.set_clip_on(False)
    return ax, height

  full = W - 2 * EDGE
  y = paragraph(EDGE, 90, fill(s["title"], figures), 104, full, 1.1, weight="bold")
  y = paragraph(EDGE, y + 22, fill(s["finding"], figures), 40, full, color=INK) + 40

  tall = aspect < 1.05
  gap, beside = 60, 340
  small = 270 if tall else (full - gap * (len(others) - 1)) / max(len(others), 3)
  f = figures["systems"][main]
  y = paragraph(EDGE, y, f"{LABELS[main]}, {f['count']} zone{'s' * (f['count'] > 1)}: {share(f)}, {span(f)}", 36, full, 1.3, weight="bold") + 16
  room = H - y - (430 if tall else 640 + small / aspect)
  wide = min(full - small - beside - 80 if tall else full, room * aspect) - less * aspect
  ax, high = draw(main, EDGE, y, wide, 1.1)
  for ring in outlines([lake]):
    ax.plot(*ring.T, color=SHORE, lw=.5)
  to = Transformer.from_crs(4269, grid.crs, always_xy=True)
  outside = [c[0] for c in s["cities"] if not outline.buffer(5000).contains(shapely.Point(to.transform(c[2], c[1])))]
  if outside:
    raise Stop(f"Not in {s['name']}: {', '.join(outside)}. Each city is a name, a latitude and a longitude.")
  halo = [patheffects.withStroke(linewidth=2.6, foreground=PAPER)]
  for name, lat, lon in s["cities"]:
    cx, cy = to.transform(lon, lat)
    right = cx < x0 + .8 * (x1 - x0)
    ax.plot(cx, cy, "o", ms=4.5, color=INK, mec=PAPER, mew=.8, zorder=5)
    ax.annotate(name, (cx, cy), (5 if right else -5, 0), textcoords="offset points", ha="left" if right else "right", va="center", size=px(30), weight="bold", path_effects=halo, zorder=6)

  def caption(name, x, y, width):
    f = figures["systems"][name]
    y = paragraph(x, y, LABELS[name], 28, width, 1.25, weight="bold")
    y = paragraph(x, y, f"{f['count']} zone{'s' * (f['count'] > 1)}", 28, width, 1.3)
    y = paragraph(x, y, share(f), 28, width, 1.3)
    return paragraph(x, y, span(f), 28, width, 1.3, color=MUTED)

  if tall:
    # Insets run down the right side, level with the top and bottom of the main map.
    tallest = (high - 40 * (len(others) - 1)) / len(others)
    small = min(small, tallest * aspect)
    left = W - EDGE - beside - small
    for i, k in enumerate(others):
      top = y + i * (high - small / aspect) / max(len(others) - 1, 1)
      draw(k, left, top, small, .45)
      caption(k, left + small + 30, top, beside - 30)
    under = y + high
  else:
    top = y + high + 60
    bottom = max(caption(k, EDGE + i * (small + gap), top, small) for i, k in enumerate(others))
    for i, k in enumerate(others):
      _, h = draw(k, EDGE + i * (small + gap), bottom + 16, small, .45)
    under = bottom + 16 + h

  y = max(under + 70, H - 360)
  write(EDGE, y, "Feet the map adds to or takes from one level mile on the ground", 32, weight="bold")
  if any(f["cover"] < 99.5 for f in figures["systems"].values()):
    fig.add_artist(plt.Rectangle(((W - EDGE - 42) / W, 1 - (y + 36) / H), 42 / W, 36 / H, color=BARE, lw=0))
    write(W - EDGE - 56, y + 2, "not covered by any zone", 28, color=MUTED, ha="right")
  each = full / len(COLORS)
  for i, c in enumerate(COLORS):
    fig.add_artist(plt.Rectangle(((EDGE + i * each) / W, 1 - (y + 96) / H), each / W, 42 / H, color=c, lw=0))
  for i, b in enumerate(BREAKS):
    write(EDGE + (i + 1) * each, y + 108, f"{b:+g}".replace("-", "−"), 28, ha="center")
  write(EDGE, y + 108, "shorter", 28, color=MUTED)
  write(W - EDGE, y + 108, "longer", 28, color=MUTED, ha="right")
  by = {z.get("designed_by") for f in figures["systems"].values() for z in f["zones"]}
  designers = "NOAA's National Geodetic Survey" + (f" and the State of {s['name']}" if "State" in by else "")
  credit = (f"Projection scale times elevation factor. Figures are from a 1 km grid and include lakes. The 2022 zones are a beta design by {designers}, and are not in official use. "
            f"Zones: NGS, retrieved {figures['sources']['retrieved']}. Elevation: USGS 3DEP. Counties and water: U.S. Census Bureau. 1983 zones: EPSG registry. {SOURCE} {s.get('credit', '')}")
  end = paragraph(EDGE, y + 178, credit, 25, full, 1.45, color=MUTED)
  if end > H - 60:
    plt.close(fig)
    return end - H + 61
  fig.savefig(s["output"] / "poster.png", facecolor=PAPER)
  plt.close(fig)
  print("drew", s["output"] / "poster.png")
  return 0
