# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
"""One test for each way a run could look right and be wrong."""
import hashlib
import json

import numpy as np
import pytest
import shapely

from flatten import check, fetch, poster, zones
from flatten.settings import Stop, clear, load, text


def test_a_hole_in_the_elevation_stops():
  z, land = np.ones((10, 10)), np.ones((10, 10), bool)
  assert "100.00%" in check.ground(z, land)
  z[:, 5:] = np.nan
  with pytest.raises(Stop, match="only 50.0%"):
    check.ground(z, land)


class Field:
  """Twenty 1 km cells in a row."""
  x, y = np.arange(20) * 1000. + 500, np.array([500.])
  lon, lat, z = np.linspace(-105, -104.8, 20)[None], np.full((1, 20), 39.), np.zeros((1, 20))

  def inside(self, shapes):
    out = np.full((1, 20), -1)
    for i, s in enumerate(shapes):
      out[0, shapely.contains_xy(s, self.x, 500)] = i
    return out


def zone(x0, x1):
  p = dict(ProjAbrv="TM", Lat0_deg=39, Lon0_W_deg=-105, ProjScale=1.0)
  return dict(name=f"{x0}", proj=zones.projection(p), shape=shapely.box(x0, 0, x1, 1000))


def test_a_sliver_is_filled_and_a_missing_county_stops():
  land = np.ones((1, 20), bool)
  _, at = zones.measure(Field(), [zone(0, 9400), zone(10000, 20000)], land, 0, whole=True)
  assert (at >= 0).all()
  with pytest.raises(Stop, match="missing from the download"):
    zones.measure(Field(), [zone(0, 5000), zone(12000, 20000)], land, 0, whole=True)


def manifest(folder, **more):
  (folder / "a.json").write_text("1")
  record = dict(layout=fetch.LAYOUT, state="Colorado", abbr="CO", sha256={"a.json": hashlib.sha256(b"1").hexdigest()}) | more
  (folder / "sources.json").write_text(json.dumps(record))
  return dict(data=folder, name="Colorado", abbr="CO")


def test_data_for_another_state_stops(tmp_path):
  s = manifest(tmp_path)
  check.untouched(s)
  with pytest.raises(Stop, match="is for Colorado"):
    check.untouched(s | dict(name="Nebraska"))


def test_data_from_older_code_and_changed_data_stop(tmp_path):
  with pytest.raises(Stop, match="not for these settings"):
    check.untouched(manifest(tmp_path, layout=1))
  with pytest.raises(Stop, match="Changed since the download: a.json"):
    check.untouched(manifest(tmp_path, sha256={"a.json": "0"}))


def test_zones_of_another_state_stop():
  z = lambda abbr, name: dict(published=dict(StateAbrv=abbr, StateName=name, ZoneCode="080001"))
  s = dict(name="Colorado", abbr="CO")
  check.one_state(s, dict(state=[z("CO", "Colorado")]), [dict(STATE="08")])
  with pytest.raises(Stop, match="another state"):
    check.one_state(s, dict(state=[z("CO", "Colorado")]), [dict(STATE="31")])
  with pytest.raises(Stop, match="another state"):
    check.one_state(s, dict(state=[z("CO", "Colorado")], complete=[z("NE", "Nebraska")]), [])


def test_edited_figures_are_not_drawn(tmp_path, monkeypatch):
  (tmp_path / "figures.json").write_text('{"within": 88.8}')
  (tmp_path / "poster.png").write_text("old")
  monkeypatch.setattr(poster, "compute", lambda s: {"within": 2.9})
  with pytest.raises(Stop, match="does not match"):
    poster.run(dict(output=tmp_path))
  assert not (tmp_path / "poster.png").exists()


def test_a_failed_download_keeps_the_old_data(tmp_path, monkeypatch):
  s = dict(id="co", data=tmp_path / "co")
  s["data"].mkdir()
  (s["data"] / "sources.json").write_text("old")
  def broken(s, folder):
    (folder / "half").write_text("x")
    raise OSError("no network")
  monkeypatch.setattr(fetch, "download", broken)
  with pytest.raises(Stop, match="no network"):
    fetch.run(s, refresh=True)
  assert (s["data"] / "sources.json").read_text() == "old"
  assert [p.name for p in tmp_path.iterdir()] == ["co"]


def test_a_short_answer_from_a_service_stops(monkeypatch):
  def get(url, **q):
    return b'{"count": 3}' if "returnCountOnly" in q else json.dumps(dict(features=[dict(id=1)] if q["resultOffset"] == 0 else [])).encode()
  monkeypatch.setattr(fetch, "get", get)
  with pytest.raises(Stop, match="1 of 3"):
    fetch.features("service")


def test_poster_text():
  text("a", "In 1983 {spc83.within}%, and {partial.within}% of the {partial.cover}% they cover.")
  for words, problem in [("Better on 97%.", "typed numbers"), ("{spc83.within:.2f}%", "placeholder"), ("{{97}}", "placeholder"), ("{spc83.zones}", "placeholder"), ("{partial.within}% of Utah", "partial.cover")]:
    with pytest.raises(Stop, match=problem):
      text("a", words)


def test_state_names_are_not_paths():
  for name in ("../utah", "/tmp/utah", "Utah", ""):
    with pytest.raises(Stop, match="not a state file name"):
      load(name)


def test_reviewed_figures_cover_every_value():
  f = {"partial": dict(low=-1.4, high=.6, within=99.8, count=79, cover=39.9)}
  check.expected({"expected": {"partial": [-1.4, .6, 99.8, 79, 39.9]}}, f)
  for wrong in ([-1.4, .6, 99.8, 70, 39.9], [-1.4, .6, 99.8, 79, 10.1]):
    with pytest.raises(Stop, match="moved"):
      check.expected({"expected": {"partial": wrong}}, f)
  with pytest.raises(Stop, match="five values"):
    check.expected({"expected": {"partial": [-1.4, .6, 99.8]}}, f)
  with pytest.raises(Stop, match="lists utm"):
    check.expected({"expected": {"utm": [0, 0, 0, 0, 0]}}, f)


def test_counties():
  def owner(state, names, extra=None):
    return zones.county_zones(state, names, extra)[1]
  assert owner("Florida", ["Miami-Dade"]) == {"Miami-Dade": 26958}
  assert owner("New Mexico", ["Doña Ana"]) == {"Doña Ana": 32113}
  assert owner("Nevada", ["Carson City"], {"Carson City": 32109}) == {"Carson City": 32109}
  with pytest.raises(Stop, match="No 1983 zone for: Carson City"):
    owner("Nevada", ["Carson City"])
  with pytest.raises(Stop, match="Grant is divided"):
    owner("Washington", ["Grant"], {"Grant": 32148})
  with pytest.raises(Stop, match="does not fit"):
    owner("Colorado", ["Denver"], {"Denver": 26953})


def test_a_county_put_in_a_zone_far_away_stops():
  broomfield = dict(BASENAME="Broomfield", CENTLON="-105.05", CENTLAT="+39.95", geometry=shapely.box(0, 0, 1000, 1000))
  s = dict(name="Colorado", spc83_counties={"Broomfield": 26955})
  with pytest.raises(Stop, match="outside that zone"):
    zones.plane_1983(s, [broomfield])


def test_wrong_elevation_stops(tmp_path):
  point = {"Zone code": "080001", "Longitude west (deg)": "-105", "Latitude (deg)": "39", "Ellipsoid height (m)": "1,600"}
  (tmp_path / "coordinates.json").write_text(json.dumps([point]))
  run = lambda z: check.heights(tmp_path, 4269, -106, 40, 1, np.full((3, 3), z), -17, {"080001"})
  assert "within 3 m" in run(1620.)
  for wrong in (0., 1620 * .3048, np.nan):
    with pytest.raises(Stop, match="example points"):
      run(wrong)


def test_a_settings_error_leaves_no_poster(tmp_path, monkeypatch):
  monkeypatch.setattr("flatten.settings.ROOT", tmp_path)
  out = tmp_path / "output" / "co"
  out.mkdir(parents=True)
  (out / "poster.png").write_text("old")
  clear("co")
  assert not any(out.iterdir())


def test_unknown_settings_and_numbers_in_city_names_stop(tmp_path, monkeypatch):
  monkeypatch.setattr("flatten.settings.ROOT", tmp_path)
  (tmp_path / "states").mkdir()
  good = 'abbr = "CO"\nname = "Colorado"\ntitle = "A"\nfinding = "B"\n'
  for more, problem in [('cities = [["Denver", 39.7, -105.0]]\n[Expected]\nutm = [0]', "Expected"), ('cities = [["99% good", 39.7, -105.0]]', "each city")]:
    (tmp_path / "states/co.toml").write_text(good + more, encoding="utf-8")
    with pytest.raises(Stop, match=problem):
      load("co")


def test_a_typing_error_in_the_settings_stops(tmp_path, monkeypatch):
  monkeypatch.setattr("flatten.settings.ROOT", tmp_path)
  (tmp_path / "states").mkdir()
  (tmp_path / "states/co.toml").write_text('abbr = = "CO"')
  with pytest.raises(Stop, match="co.toml can't be read.*line 1"):
    load("co")
