import numpy as np
import pytest

from flatten.check import degrees, expected, untouched
from flatten.settings import Stop, load
from flatten.zones import per_mile, plane_1983, projection

# NGS example points, retrieved 2026-12-28: one zone of each projection type.
from tests.ngs_points import POINTS


@pytest.mark.parametrize("zone, lon, lat, x, y, k", POINTS, ids=[p[0]["ProjAbrv"] for p in POINTS])
def test_projections_match_ngs(zone, lon, lat, x, y, k):
  proj = projection(zone, false=True)
  assert np.hypot(*np.subtract(proj(lon, lat), (x, y))) < .002
  assert abs(proj.get_factors(lon, lat).meridional_scale - k) < 5e-9


def test_height_makes_a_mapped_mile_shorter():
  zone = dict(ProjAbrv="TM", Lat0_deg=39, Lon0_W_deg=-111, ProjScale=1.0)
  sea, high = per_mile(projection(zone), np.array([-111., -111.]), np.array([40., 40.]), np.array([0., 1609.344]), 0)
  assert abs(sea) < 1e-6
  assert high == pytest.approx(-1.333, abs=.002)  # a mile up


def test_degrees():
  assert degrees("27°24'N") == pytest.approx(27.4)
  assert degrees("85°18'W") == pytest.approx(-85.3)


def test_a_county_without_a_1983_zone_stops():
  with pytest.raises(Stop, match="Newcounty"):
    plane_1983(dict(name="Colorado"), [dict(BASENAME="Newcounty", geometry=None)])


def test_typed_numbers_in_the_text_stop(tmp_path, monkeypatch):
  monkeypatch.setattr("flatten.settings.ROOT", tmp_path)
  (tmp_path / "states").mkdir()
  text = 'abbr = "CO"\nname = "Colorado"\ntitle = "A mile"\ncities = [["Denver", 39.7, -105.0]]\nfinding = "{}"\n'
  (tmp_path / "states/a.toml").write_text(text.replace("{}", "Better on 97% of it in 2022."))
  (tmp_path / "states/b.toml").write_text(text.replace("{}", "Better on {complete.within}% of it in 2022."))
  with pytest.raises(Stop, match="typed numbers"):
    load("a")
  assert load("b")["name"] == "Colorado"


def test_a_changed_download_stops(tmp_path):
  (tmp_path / "a.json").write_text("1")
  (tmp_path / "sources.json").write_text('{"sha256": {"a.json": "0"}}')
  with pytest.raises(Stop, match="Changed since the download: a.json"):
    untouched(tmp_path)


def test_expected_figures_for_a_missing_system_stop():
  with pytest.raises(Stop, match="partial"):
    expected({"expected": {"partial": [0, 0, 0]}}, {"utm": {}})
