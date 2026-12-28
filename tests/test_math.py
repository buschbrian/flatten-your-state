# From Flatten Your State by Brian Busch, https://github.com/buschbrian/flatten-your-state (MIT License). If you reuse this, keep this line and credit the source.
import numpy as np
import pytest

from flatten.check import degrees
from flatten.zones import per_mile, projection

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
