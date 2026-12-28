# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""Download everything one state needs into data/<state>. All sources are national, so no state has to publish anything."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import hashlib
from http.client import HTTPException
import json
import shutil
import urllib.parse
import urllib.request

import numpy as np
import rasterio
import rasterio.errors
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from pyproj import Transformer
import shapely

from .settings import Stop

NGS = "https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/Alpha_SPCS2022_{}_Zones_Feature_Layer_View/FeatureServer/0"
NGS_TABLES = "https://beta.ngs.noaa.gov/SPCS/json_data/"
GEOID = "/vsicurl/https://cdn.proj.org/"
GEOIDS = ["us_noaa_g2018u0.tif", "us_noaa_g2018p0.tif", "us_noaa_g2012bh0.tif"]  # the 48 states, Puerto Rico, Hawaii
CENSUS = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/"
DEM = "/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/USGS_Seamless_DEM_1.vrt"
SETS = {"state": "Statewide", "complete": "Multizone_Complete", "partial": "Multizone_Partial"}
CELL = 250  # m
STRIPS = 6
LAYOUT = 2  # raise this when the downloaded files change, so that older ones are not used


def get(url, **query):
  with urllib.request.urlopen(url + ("?" + urllib.parse.urlencode(query) if query else ""), timeout=120) as r:
    return r.read()


def features(url, **query):
  """Every feature of a query, page by page, against the count the service gives."""
  total = json.loads(get(url + "/query", returnCountOnly="true", f="json", **{k: v for k, v in query.items() if k != "maxAllowableOffset"})).get("count")
  if total is None:
    raise Stop(f"{url} gave no count.")
  found = {}
  while len(found) < total:
    before = len(found)
    page = json.loads(get(url + "/query", outFields="*", outSR=4269, f="geojson", resultOffset=before, **query))
    if "features" not in page:
      raise Stop(f"{url} answered {str(page)[:200]}")
    found |= {f["id"]: f for f in page["features"]}
    if len(found) == before:
      raise Stop(f"{url} stopped at {before} of {total} features.")
  return {"type": "FeatureCollection", "features": list(found.values())}


def write(folder, name, data):
  (folder / name).write_text(json.dumps(data, sort_keys=True))


def frame(shape):
  """An equal-area projection that suits the state, and a grid of whole kilometers around it."""
  w, s, e, n = shape.bounds
  if e - w > 30:
    raise Stop("This state crosses the 180th meridian or is too wide for one map. Alaska needs its own frame.")
  sixth = (n - s) / 6
  crs = f"+proj=aea +lat_1={s + sixth:.3f} +lat_2={n - sixth:.3f} +lat_0={(s + n) / 2:.3f} +lon_0={(w + e) / 2:.3f} +datum=NAD83 +units=m"
  to = Transformer.from_crs(4269, crs, always_xy=True)
  x0, y0, x1, y1 = shapely.transform(shape, to.transform, interleaved=False).bounds
  west, south, east, north = (int(v) * 1000 for v in (np.floor(x0 / 1000) - 2, np.floor(y0 / 1000) - 2, np.ceil(x1 / 1000) + 2, np.ceil(y1 / 1000) + 2))
  return dict(crs=crs, west=west, north=north, cols=(east - west) // CELL, rows=(north - south) // CELL, cell=CELL)


def strip(g, first, rows):
  """Part of the elevation grid, averaged from the 1 arc-second model. Overview level 1 has cells of about 120 m."""
  with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIPLEX="YES", GDAL_HTTP_MAX_RETRY="3"):
    with rasterio.open(DEM, overview_level=1) as src, WarpedVRT(
        src, crs=g["crs"], transform=from_origin(g["west"], g["north"] - first * CELL, CELL, CELL), width=g["cols"], height=rows,
        resampling=Resampling.average, nodata=-9999) as v:
      return v.read(1).astype("f4")


def elevation(folder, g):
  edges = np.linspace(0, g["rows"] / 4, STRIPS + 1).astype(int) * 4
  with ThreadPoolExecutor(STRIPS) as pool:
    z = np.vstack(list(pool.map(lambda a, b: strip(g, a, b - a), edges[:-1].tolist(), edges[1:].tolist())))
  np.save(folder / "elevation.npy", z)


def geoid(folder, shape):
  """The mean geoid height at points inside the state. One value is enough: 6 m changes a mile by 0.005 ft.

  This reads the grid file, whose longitudes run east from Greenwich. The NGS web service can answer with another caller's height when requests overlap.
  """
  w, s, e, n = shape.bounds
  spots = [p for x in np.linspace(w, e, 12)[1:-1] for y in np.linspace(s, n, 12)[1:-1] if shape.contains(p := shapely.Point(x, y))] or [shape.representative_point()]
  for name in GEOIDS:
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(GEOID + name) as grid:
      if shapely.box(*grid.bounds).contains(shapely.box(w + 360, s, e + 360, n)):
        heights = [float(v[0]) for v in grid.sample([(p.x + 360, p.y) for p in spots])]
        if not all(-60 < h < 40 and h != grid.nodata for h in heights):
          raise Stop(f"{name} has no geoid height for part of the state.")
        write(folder, "geoid.json", dict(grid=name, points=len(heights), low=round(min(heights), 2), high=round(max(heights), 2), mean=round(float(np.mean(heights)), 2)))
        return
  raise Stop("No geoid grid covers this state.")


def lakes(folder, shape):
  w, s, e, n = shape.bounds
  found = features(CENSUS + "Hydro/MapServer/1", where="AREAWATER > 5000000", geometry=f"{w},{s},{e},{n}", geometryType="esriGeometryEnvelope", inSR=4269,
                   maxAllowableOffset=.001)
  write(folder, "lakes.geojson", found)


def download(s, folder):
  zones = lambda key: write(folder, f"{key}.geojson", features(NGS.format(SETS[key]), where=f"StateAbrv='{s['abbr']}'"))
  table = lambda name: (folder / f"{name}.json").write_bytes(get(NGS_TABLES + f"{name}.json"))
  with ThreadPoolExecutor(8) as pool:
    jobs = [pool.submit(zones, k) for k in SETS] + [pool.submit(table, t) for t in ("zoneDefinitions", "coordinates")]
    edited = {k: pool.submit(lambda k=k: json.loads(get(NGS.format(SETS[k]), f="json"))["editingInfo"]["dataLastEditDate"]) for k in SETS}
    for j in jobs:
      j.result()
    state = json.loads((folder / "state.geojson").read_text())["features"]
    if len(state) != 1:
      raise Stop(f"NGS has {len(state)} statewide zones for {s['abbr']}, not one. Check abbr.")
    if state[0]["properties"]["StateName"] != s["name"]:
      raise Stop(f"{s['abbr']} is {state[0]['properties']['StateName']}, and the settings say {s['name']}.")
    shape = shapely.make_valid(shapely.geometry.shape(state[0]["geometry"]))
    g = frame(shape)
    write(folder, "frame.json", g)
    fips = state[0]["properties"]["ZoneCode"][:2]
    counties = lambda: write(folder, "counties.geojson", features(CENSUS + "State_County/MapServer/1", where=f"STATE='{fips}'", maxAllowableOffset=.001))
    for j in [pool.submit(counties), pool.submit(elevation, folder, g), pool.submit(geoid, folder, shape), pool.submit(lakes, folder, shape)]:
      j.result()
    write(folder, "sources.json", dict(
      layout=LAYOUT, state=s["name"], abbr=s["abbr"], retrieved=datetime.now(UTC).date().isoformat(),
      ngs_layers_edited={k: datetime.fromtimestamp(f.result() / 1000, UTC).date().isoformat() for k, f in edited.items()},
      sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir()) if p.name != "sources.json"}))


def run(s, refresh=False):
  """Download beside the old data, and replace it only when everything has arrived."""
  folder, new = s["data"], s["data"].with_name(f".{s['id']}-new")
  if (folder / "sources.json").exists() and not refresh:
    print("using the data in", folder)
    return
  shutil.rmtree(new, ignore_errors=True)
  new.mkdir(parents=True)
  try:
    download(s, new)
    if folder.exists():
      shutil.rmtree(folder)
    new.rename(folder)
  except (OSError, HTTPException, ValueError, KeyError, rasterio.errors.RasterioError) as problem:
    raise Stop(f"The download failed, and any earlier data was kept: {type(problem).__name__}: {problem}") from problem
  finally:
    shutil.rmtree(new, ignore_errors=True)
  print("downloaded to", folder)
