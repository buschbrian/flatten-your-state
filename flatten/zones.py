# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""The coordinate systems, and how far a mapped mile is from a mile on the ground.

A projection has a scale factor k at each point. Height above the ellipsoid shrinks a ground distance by R / (R + h).
Their product is the combined factor. (combined factor - 1) x 5280 is feet per mile: negative means the mapped mile is shorter.
"""
import json
import re
import unicodedata

import geopandas as gpd
import numpy as np
from pyproj import CRS, Proj, Transformer
from pyproj.database import query_crs_info
from rasterio.enums import MergeAlg
from rasterio.features import rasterize
from rasterio.transform import from_origin
import shapely

from .settings import Stop

A, F = 6378137.0, 1 / 298.257222101
E2 = F * (2 - F)
SLIVER = 1000  # m, the widest gap between a county line and the NGS outline that is filled
LABELS = {"utm": "UTM", "spc83": "State Plane 1983", "state": "2022 statewide", "complete": "2022 regional", "partial": "2022 low-distortion"}
KINDS = {"TM": "Transverse Mercator", "LC1": "Lambert conformal conic", "OMC": "Oblique Mercator"}


def projection(p, false=False):
  """The PROJ definition of an NGS zone. The false origin moves coordinates but not the scale, so it is only used to check points."""
  lat, lon = p["Lat0_deg"], p["Lon0_W_deg"]
  common = dict(k_0=p["ProjScale"], ellps="GRS80", x_0=p["FalseE_m"] if false else 0, y_0=p["FalseN_m"] if false else 0)
  if p["ProjAbrv"] == "LC1":
    return Proj(proj="lcc", lat_1=lat, lat_0=lat, lon_0=lon, **common)
  if p["ProjAbrv"] == "TM":
    return Proj(proj="tmerc", lat_0=lat, lon_0=lon, **common)
  if p["ProjAbrv"] == "OMC":
    return Proj(proj="omerc", lat_0=lat, lonc=lon, alpha=p["SkewAz_deg"], gamma=p["SkewAz_deg"], **common)
  raise Stop(f"Zone {p['ZoneCode']} has a projection this code does not know: {p['ProjAbrv']}")


def per_mile(proj, lon, lat, height, geoid):
  k = np.asarray(proj.get_factors(lon, lat).meridional_scale)
  s2 = np.sin(np.radians(lat)) ** 2
  r = np.sqrt(A * (1 - E2) / (1 - E2 * s2) ** 1.5 * A / np.sqrt(1 - E2 * s2))
  return (k * r / (r + height + geoid) - 1) * 5280


class Grid:
  """Square cells over the state, with the longitude, latitude and ground height at each center."""

  def __init__(self, folder, step=1):
    g = json.loads((folder / "frame.json").read_text())
    z = np.load(folder / "elevation.npy")
    self.crs, self.west, self.north, self.cell = g["crs"], g["west"], g["north"], g["cell"] * step
    self.rows, self.cols = g["rows"] // step, g["cols"] // step
    middle = slice(step // 4, step - step // 4)  # a 1 km cell takes the 500 m of ground at its center, close to the Utah posters
    blocks = np.where(z > -500, z, np.nan)[:self.rows * step, :self.cols * step].reshape(self.rows, step, self.cols, step)[:, middle, :, middle]
    known = np.isfinite(blocks).sum((1, 3))
    self.z = np.where(known > 0, np.nansum(blocks, (1, 3)) / np.maximum(known, 1), np.nan)
    self.transform = from_origin(self.west, self.north, self.cell, self.cell)
    self.x = self.west + (np.arange(self.cols) + .5) * self.cell
    self.y = self.north - (np.arange(self.rows) + .5) * self.cell
    self.extent = (self.west, self.west + self.cols * self.cell, self.north - self.rows * self.cell, self.north)
    x, y = np.meshgrid(self.x, self.y)
    self.lon, self.lat = Transformer.from_crs(self.crs, 4269, always_xy=True).transform(x, y)

  def inside(self, shapes):
    """The number of the shape at each cell center, or -1."""
    return rasterize([(s, i) for i, s in enumerate(shapes)], (self.rows, self.cols), fill=-1, transform=self.transform, dtype="i4")

  def stacked(self, shapes):
    return rasterize([(s, 1) for s in shapes], (self.rows, self.cols), transform=self.transform, dtype="i4", merge_alg=MergeAlg.add)


def read(folder, name, crs):
  data = json.loads((folder / f"{name}.geojson").read_text())["features"]
  if not data:
    return []
  f = gpd.GeoDataFrame.from_features(data, crs=4269).to_crs(crs)
  f["geometry"] = [shapely.make_valid(g) for g in f.geometry]
  return f.to_dict("records")


def plain(name):
  letters = unicodedata.normalize("NFKD", name.lower()).encode("ascii", "ignore").decode()
  return re.sub(r"[^a-z]", "", letters.replace("saint", "st"))


# The same counties under another spelling in EPSG: two renamed ones and a typing error.
EPSG_NAMES = {"Miami-Dade": "Dade", "Oglala Lakota": "Shannon", "Mountrail": "Mountrial"}


def county_zones(state, names, extra=None):
  """The EPSG code of the 1983 zone of each county, from the county lists in the registry that comes with PROJ."""
  start, extra, found = f"United States (USA) - {state}", extra or {}, {}
  for c in query_crs_info(auth_name="EPSG", pj_types=["PROJECTED_CRS"]):
    code = int(c.code)
    if (26929 <= code <= 26998 or 32100 <= code <= 32158 or code == 2205) and re.match(re.escape(start) + r"\W", c.area_of_use.name):
      found[code] = (c.name.removeprefix("NAD83 / "), c.area_of_use.name[len(start):], c.area_of_use.bounds)
  if not found:
    raise Stop(f"EPSG has no 1983 zone for {state}. The 1983 comparison needs code for this state.")
  if len(found) == 1:
    return found, dict.fromkeys(names, next(iter(found)))
  owner, split = {}, set()
  for code, (name, area, _) in found.items():
    listed = re.search(r"(?:counties|parishes)(?: and [a-z ]+)?(?: of)?:? ?(.+)$", area)
    if not listed:
      raise Stop(f"EPSG describes {name} without a county list ({area.strip(' -')}). The 1983 comparison needs code for this state.")
    for county in listed[1].rstrip(".").split(";"):
      if re.search(r"\d", county) or owner.get(plain(county), code) != code:
        split.add(plain(re.split(r" (?:north|south|east|west|that|\()", county.strip())[0]))
      owner[plain(county)] = code
  by_name = {n: owner.get(plain(EPSG_NAMES.get(n, n))) for n in names}
  divided = [n for n in names if plain(n) in split]
  if divided:
    raise Stop(f"{', '.join(divided)} is divided between two 1983 zones. The 1983 comparison needs code for this state. Do not put the whole county in one zone.")
  for county, code in extra.items():
    if code not in found or county not in by_name or by_name[county]:
      raise Stop(f"[spc83_counties] {county} = {code} does not fit. It takes only counties that EPSG leaves out, and only these codes: {', '.join(f'{c} {n}' for c, (n, *_) in found.items())}")
    by_name[county] = code
  lost = sorted(n for n, code in by_name.items() if not code)
  if lost:
    raise Stop(f"No 1983 zone for: {', '.join(lost)}. Look up each one in state law or an NGS list, then add it to [spc83_counties] with the source. "
               f"Zones: {', '.join(f'{c} {n}' for c, (n, *_) in found.items())}")
  return found, by_name


def plane_1983(s, counties):
  extra = s.get("spc83_counties", {})
  found, owner = county_zones(s["name"], [c["BASENAME"] for c in counties], extra)
  for c in counties:
    if c["BASENAME"] in extra:
      (west, south, east, north), lon, lat = found[owner[c["BASENAME"]]][2], float(c["CENTLON"]), float(c["CENTLAT"])
      if not (west <= lon <= east and south <= lat <= north):
        raise Stop(f"[spc83_counties] puts {c['BASENAME']} in {found[owner[c['BASENAME']]][0]}, but it lies outside that zone.")
  # The simplified county lines leave slivers of up to about 100 m between neighbors.
  join = lambda some: shapely.unary_union([c["geometry"] for c in some]).buffer(150).buffer(-150)
  return [dict(name=name, proj=Proj(CRS.from_epsg(code)), shape=join([c for c in counties if owner[c["BASENAME"]] == code])) for code, (name, *_) in found.items()]


def utm(grid, land):
  to = Transformer.from_crs(4269, grid.crs, always_xy=True)
  out = []
  for n in np.unique((grid.lon[land] + 180) // 6 + 1).astype(int):
    lon = -180 + 6 * (n - 1)
    strip = shapely.segmentize(shapely.box(lon, grid.lat.min() - 1, lon + 6, grid.lat.max() + 1), .1)
    out.append(dict(name=f"UTM zone {n}N", proj=Proj(CRS.from_epsg(26900 + int(n))), shape=shapely.transform(strip, to.transform, interleaved=False)))
  return out


def systems(s, grid):
  """The state outline, the cells inside it, and a list of zones for each system the state has."""
  folder = s["data"]
  sets = {k: [dict(name=r["NamePart"] or r["NameFull"], code=r["ZoneCode"], kind=r["ProjAbrv"], designer=r["DesignBy"], proj=projection(r), shape=r["geometry"], published=r)
              for r in read(folder, k, grid.crs)] for k in ("state", "complete", "partial")}
  outline = sets["state"][0]["shape"]
  land = grid.inside([outline]) == 0
  first = {"utm": utm(grid, land), "spc83": plane_1983(s, read(folder, "counties", grid.crs))}
  return outline, land, {k: v for k, v in (first | sets).items() if v}


def measure(grid, zones, land, geoid, whole=False):
  """Feet per mile at each cell, and the zone it is in. With whole, a sliver between a county line and the NGS outline takes the nearest zone."""
  at = np.where(land, grid.inside([z["shape"] for z in zones]), -1)
  if whole and (gap := land & (at < 0)).any():
    r, c = np.nonzero(gap)
    spots, shapes = shapely.points(grid.x[c], grid.y[r]), np.array([z["shape"] for z in zones])
    near = shapely.STRtree(shapes).nearest(spots)
    if (far := shapely.distance(spots, shapes[near]).max()) > SLIVER:
      raise Stop(f"Part of the state is {far / 1000:.1f} km from any zone of {', '.join(z['name'] for z in zones)}. A county may be missing from the download.")
    at[gap] = near
  out = np.full(at.shape, np.nan)
  for i, z in enumerate(zones):
    here = at == i
    if here.any():
      out[here] = per_mile(z["proj"], grid.lon[here], grid.lat[here], grid.z[here], geoid)
  return out, at
